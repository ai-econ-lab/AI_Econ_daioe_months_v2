"""Tests for the employment and exposure queries."""

from datetime import date

import polars as pl
import pytest

from src.calcs import (
    get_comp_year_data,
    get_comparison_employment,
    get_occ_core,
    get_occ_employment,
    sum_employment,
)
from src.constants import AI_LEVEL_COLS, AI_PCTL_COLS, AI_WAVG_COLS

NO_SCORE = "daioe_imgcompr_wavg"


@pytest.fixture
def lf() -> pl.LazyFrame:
    """Two occupations over five months; women cooks are suppressed in March."""
    rows = [
        # occupation, month, gender, count, change, score
        ("Cooks", date(2023, 11, 1), "men", 90.0, None, 1.0),
        ("Cooks", date(2023, 12, 1), "men", 120.0, 30.0, 1.0),
        ("Cooks", date(2024, 1, 1), "men", 150.0, 30.0, 1.0),
        ("Cooks", date(2024, 2, 1), "men", 100.0, -50.0, 1.0),
        ("Cooks", date(2024, 3, 1), "men", 110.0, 10.0, 1.0),
        ("Cooks", date(2024, 1, 1), "women", 50.0, None, 1.0),
        ("Cooks", date(2024, 2, 1), "women", 60.0, 10.0, 1.0),
        ("Cooks", date(2024, 3, 1), "women", None, None, 1.0),
        ("Kings", date(2024, 1, 1), "men", 7.0, 7.0, 5.0),
        ("Kings", date(2024, 2, 1), "men", 8.0, 1.0, 5.0),
    ]
    names = ["occupation", "month_date", "gender", "emp_count", "chg_1m", "score"]
    df = pl.DataFrame(rows, schema=names, orient="row")
    return df.with_columns(
        pl.col("month_date").dt.year().cast(pl.Int64).alias("year"),
        pl.col("month_date").dt.strftime("%Y-%b").alias("month"),
        *[pl.col("chg_1m").alias(f"chg_{lag}m") for lag in (3, 6)],
        *[
            pl.when(pl.lit(NO_SCORE not in c)).then("score").alias(c)
            for c in AI_WAVG_COLS + AI_PCTL_COLS
        ],
        *[pl.col("score").alias(c) for c in AI_LEVEL_COLS],
    ).lazy()


def test_percent_change_uses_summed_counts(lf: pl.LazyFrame) -> None:
    """A group's change is relative to its earlier total."""
    february = lf.filter(pl.col("month") == "2024-Feb", occupation="Cooks")
    result = sum_employment(february, "occupation").collect().row(0, named=True)
    assert result["emp_count"] == 160
    assert result["chg_1m"] == -40
    assert result["pct_chg_1m"] == -20


def test_percent_change_from_zero_is_null(lf: pl.LazyFrame) -> None:
    """Growth from zero has no percentage."""
    kings = lf.filter(pl.col("month") == "2024-Jan", occupation="Kings")
    result = sum_employment(kings, "occupation").collect()
    assert result["chg_1m"].item() == 7
    assert result["pct_chg_1m"].item() is None


def test_suppressed_month_is_null_not_zero(lf: pl.LazyFrame) -> None:
    """A month without any estimate for the group stays in the data as null."""
    women = get_comparison_employment(lf, ["Cooks"], "women", (2024, 2024))
    assert women["emp_count"].to_list() == [50, 60, None]
    assert women["pct_chg_1m"].to_list() == [None, 20, None]
    summary = get_comp_year_data(lf, ["Cooks"], 2024, "women")[0]
    assert summary.row(0) == ("Cooks", None, None, None, None)


def test_smoothing_uses_months_before_the_range(lf: pl.LazyFrame) -> None:
    """January averages over November to January, though 2023 is not shown."""
    men = get_comparison_employment(lf, ["Cooks"], "men", (2024, 2024), smooth=True)
    assert men["month"].to_list() == ["2024-Jan", "2024-Feb", "2024-Mar"]
    assert men["emp_count"].to_list() == [120, pytest.approx(370 / 3), 120]


def test_smoothing_keeps_series_apart(lf: pl.LazyFrame) -> None:
    """The first months of a series do not use another series' last months."""
    trend = get_comparison_employment(
        lf,
        ["Cooks", "Kings"],
        "All",
        (2023, 2024),
        smooth=True,
    )
    assert trend.filter(occupation="Kings")["emp_count"].to_list() == [7, 7.5]


def test_gender_lines_are_added_to_the_total(lf: pl.LazyFrame) -> None:
    """The total always covers both genders; chosen genders are extra series."""
    total = get_occ_employment(lf, "Cooks", (2024, 2024))
    assert total["gender"].unique().to_list() == ["All"]
    assert total["emp_count"].to_list() == [200, 160, 110]
    overlay = get_occ_employment(lf, "Cooks", (2024, 2024), ("women",))
    assert overlay.filter(gender="All").equals(total)
    assert overlay.filter(gender="Women")["emp_count"].to_list() == [50, 60, None]
    assert set(overlay["gender"]) == {"All", "Women"}


def test_occ_core_uses_the_latest_month(lf: pl.LazyFrame) -> None:
    """The summary covers both genders in the year's last month."""
    summary, _ = get_occ_core(lf, "Kings", 2024)
    assert summary["month"] == "2024-Feb"
    assert summary["emp_count"] == 8
    assert summary["pct_chg_1m"] == pytest.approx(100 / 7)
    assert get_occ_core(lf, "Cooks", 2023)[0]["month"] == "2023-Dec"


def test_occ_core_leaves_out_a_missing_sub_domain(lf: pl.LazyFrame) -> None:
    """A sub-domain without a score has no row, instead of a zero."""
    _, exposure = get_occ_core(lf, "Cooks", 2024)
    assert exposure.height == len(AI_WAVG_COLS) - 1
    assert not exposure["domain"].str.contains("Image Comprehension").any()
    assert exposure["level_label"].unique().to_list() == ["Very Low"]


def test_occ_core_without_data(lf: pl.LazyFrame) -> None:
    """A year without data gives no summary and no exposure."""
    summary, exposure = get_occ_core(lf, "Kings", 2023)
    assert summary is None
    assert exposure.is_empty()


def test_comparison(lf: pl.LazyFrame) -> None:
    """Each occupation has its own latest month; gender leaves AI scores alone."""
    names = ["Kings", "Cooks"]
    summary, ranks = get_comp_year_data(lf, names, 2024, "All")
    assert summary.select("occupation", "emp_count").rows() == [
        ("Cooks", 110),
        ("Kings", 8),
    ]
    assert ranks.select("occupation", AI_PCTL_COLS[0]).rows() == [
        ("Cooks", 1),
        ("Kings", 5),
    ]
    men = get_comp_year_data(lf, names, 2024, "men")[1]
    assert men.equals(ranks)


def test_comparison_without_occupations(lf: pl.LazyFrame) -> None:
    """An empty selection gives empty frames."""
    assert get_comparison_employment(lf, [], "All", (2023, 2024)).is_empty()
    assert all(df.is_empty() for df in get_comp_year_data(lf, [], 2024, "All"))
