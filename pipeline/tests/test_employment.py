"""Tests for daioe.employment."""

from datetime import date

import polars as pl
import pytest

from daioe.employment import add_changes, prepare_employment


def monthly(
    values: list[str], sex: str = "men", code: str = "1", start: date = date(2015, 1, 1)
) -> pl.LazyFrame:
    """Build the SCB stage's output for one group from a start month."""
    later = pl.format("{}mo", pl.int_range(pl.len()))
    return pl.LazyFrame({"value": values}).select(
        pl.lit(code).alias("code_1"),
        pl.lit(sex).alias("sex"),
        pl.lit(start).dt.offset_by(later).dt.strftime("%Y-%b").alias("month"),
        "value",
        pl.lit("Managers").alias("occupation"),
    )


def changes(scb_lf: pl.LazyFrame) -> pl.DataFrame:
    """Prepare employment, add the changes and sort by group and date."""
    return add_changes(prepare_employment(scb_lf)).sort("sex", "date").collect()


def test_prepare_employment_reads_numbers_and_years() -> None:
    """Text becomes numbers, and the year comes from the month."""
    out = prepare_employment(monthly(["1.5"])).collect()

    assert out.select("month", "year", "emp_count").rows() == [("2015-Jan", 2015, 1.5)]


def test_prepare_employment_drops_the_military() -> None:
    """Codes starting with 0 go."""
    scb_lf = pl.concat([monthly(["1.5"], code="0"), monthly(["2.5"], code="1")])

    assert prepare_employment(scb_lf).collect()["code_1"].to_list() == ["1"]


def test_suppressed_months_stay_missing() -> None:
    """A suppressed month is null, not 0, and so is every change that uses it."""
    out = changes(monthly(["10", "..", "12", "13"]))

    assert out["emp_count"].to_list() == [10, None, 12, 13]
    assert out["chg_1m"].to_list() == [None, None, None, 1]
    assert out["pct_chg_1m"].to_list()[:3] == [None, None, None]
    assert out["chg_3m"].to_list() == [None, None, None, 3]


def test_scb_total_becomes_a_column() -> None:
    """The total is kept when women are suppressed, and adds no rows."""
    out = changes(
        pl.concat(
            [
                monthly(["10", "11"]),
                monthly(["5", ".."], "women"),
                monthly(["15.1", "17"], "total"),
                monthly(["8"], "total", code="2"),
                monthly(["8"], code="2"),
            ]
        )
    ).filter(code_1="1")

    assert out.select("sex", "emp_count", "emp_total").rows() == [
        ("men", 10, 15.1),
        ("men", 11, 17),
        ("women", 5, 15.1),
        ("women", None, 17),
    ]


def test_suppressed_total_stays_missing() -> None:
    """The total is not replaced by the sum of men and women."""
    out = changes(pl.concat([monthly(["10"]), monthly([".."], "total")]))

    assert out["emp_total"].to_list() == [None]


def test_changes_compare_with_1_3_and_6_months_earlier() -> None:
    """The latest month is compared with the right earlier months."""
    out = changes(monthly(["100", "110", "120", "150", "160", "180", "200"]))

    latest = out.row(-1, named=True)

    assert (latest["chg_1m"], latest["chg_3m"], latest["chg_6m"]) == (20, 50, 100)
    assert latest["pct_chg_1m"] == pytest.approx(100 / 9)
    assert latest["pct_chg_3m"] == pytest.approx(100 / 3)
    assert latest["pct_chg_6m"] == pytest.approx(100.0)


def test_changes_cross_the_year_boundary() -> None:
    """January is compared with December, and March with the year before too."""
    values = ["1", "2", "4", "8", "16", "32", "64"]
    out = changes(monthly(values, start=date(2015, 10, 1)))

    assert out["month"].to_list()[2:4] == ["2015-Dec", "2016-Jan"]
    assert out["chg_1m"].to_list() == [None, 1, 2, 4, 8, 16, 32]
    assert out["chg_3m"].to_list() == [None, None, None, 7, 14, 28, 56]
    assert out["chg_6m"].to_list() == [None] * 6 + [63]
    assert out["pct_chg_1m"].to_list() == [None] + [100.0] * 6


def test_changes_keep_groups_separate() -> None:
    """One group's first month is never compared with another group's last."""
    out = changes(pl.concat([monthly(["10", "11"]), monthly(["50", "40"], "women")]))

    assert out["chg_1m"].to_list() == [None, 1, None, -10]


def test_change_from_zero_has_no_percentage() -> None:
    """Growth from a real zero counts as jobs, but has no percentage."""
    out = changes(monthly(["0", "4"]))

    assert out["chg_1m"].to_list() == [None, 4]
    assert out["pct_chg_1m"].to_list() == [None, None]
