"""Tests for the dataset checks that run before publishing."""

import sys
from pathlib import Path

import polars as pl
import pytest

from checks.previous import check_against_previous
from checks.structure import check_structure
from checks.values import check_values
from validate import main

# The app's data folder in the repository root.
DATA_DIR: Path = Path(__file__).resolve().parents[2] / "data"


@pytest.fixture(scope="module")
def dataset() -> pl.DataFrame:
    """Return the published dataset."""
    return pl.read_parquet(DATA_DIR / "scb_months_lvl1.parquet")


def test_published_dataset_passes(dataset: pl.DataFrame) -> None:
    """The dataset in the repository passes every check, also against itself."""
    assert check_structure(dataset) == []
    assert check_values(dataset) == []
    assert check_against_previous(dataset, dataset) == []


@pytest.mark.parametrize(
    "column", ["emp_count", "emp_total", "chg_3m", "daioe_carried_forward"]
)
def test_missing_required_column_fails(dataset: pl.DataFrame, column: str) -> None:
    """Both checks report a missing column instead of crashing on it."""
    shorter = dataset.drop(column)
    assert check_structure(shorter) == [f"missing required columns: ['{column}']"]
    assert check_against_previous(shorter, dataset) == [
        f"columns missing versus the deployed data: ['{column}']"
    ]


def test_duplicate_rows_fail(dataset: pl.DataFrame) -> None:
    """A repeated row is reported."""
    failures = check_structure(pl.concat([dataset, dataset.head(1)]))
    assert failures[0].startswith("1 duplicate rows")


def test_unknown_or_missing_groups_fail(dataset: pl.DataFrame) -> None:
    """Every occupation group and both sexes have to be there."""
    fewer = dataset.filter(pl.col("code_1") != "5")
    renamed = dataset.with_columns(pl.col("sex").replace("women", "total"))
    assert any("occupation codes are" in f for f in check_structure(fewer))
    assert check_structure(renamed) == [
        "sexes are ['men', 'total'], expected ['men', 'women']"
    ]


def test_missing_months_fail(dataset: pl.DataFrame) -> None:
    """A gap, a late start and an incomplete month are each reported."""
    month = pl.col("month")
    gap = dataset.filter(month != "2020-Mar")
    late = dataset.filter(month != "2015-Jan")
    incomplete = dataset.slice(1)
    assert check_structure(gap) == ["months are not contiguous"]
    assert check_structure(late) == ["first month is 2015-Feb, expected 2015-Jan"]
    [failure] = check_structure(incomplete)
    assert "number of rows" in failure


def test_carried_forward_must_be_true_or_false(dataset: pl.DataFrame) -> None:
    """Numbers and missing values are reported."""
    flag = pl.col("daioe_carried_forward")
    number = dataset.with_columns(flag.cast(pl.Float64))
    missing = dataset.with_columns(pl.when(pl.col("year") > 2015).then(flag))
    rows = dataset.filter(pl.col("year") == 2015).height
    assert check_structure(number) == [
        "daioe_carried_forward is Float64, expected Boolean"
    ]
    assert check_structure(missing) == [f"daioe_carried_forward: {rows} null values"]


def test_impossible_values_fail(dataset: pl.DataFrame) -> None:
    """NaN, percentiles over 100 and levels over 5 are reported by column."""
    broken = dataset.with_columns(
        pl.lit(float("nan")).alias("daioe_genai_avg"),
        pl.lit(101.0).alias("pctl_daioe_genai_wavg"),
        pl.lit(6.0).alias("daioe_genai_Level_Exposure"),
    )
    assert check_values(broken) == [
        f"daioe_genai_avg: {dataset.height} NaN/inf values",
        "pctl_daioe_genai_wavg: outside 0-100 (min 101.0, max 101.0)",
        "daioe_genai_Level_Exposure: outside 1-5 (min 6.0, max 6.0)",
    ]


def test_implausible_employment_fails(dataset: pl.DataFrame) -> None:
    """Negative counts fail, and so do totals of overlapping categories."""
    count = pl.col("emp_count")
    negative = dataset.with_columns(-count)
    tripled = dataset.with_columns(count * 2.7)
    assert "emp_count has negative values" in check_values(negative)
    assert any("total employment outside" in f for f in check_values(tripled))


def test_totals_must_match_men_and_women(dataset: pl.DataFrame) -> None:
    """A wrong total, a missing one and one that differs by sex are reported."""
    march = (pl.col("code_1") == "2") & (pl.col("month") == "2020-Mar")
    total = pl.col("emp_total")
    for rows, value in (
        (march, total + 0.3),
        (march, total - 0.3),
        (march, None),
        (march & (pl.col("sex") == "men"), total + 0.1),
    ):
        wrong = pl.when(rows).then(value).otherwise(total).alias("emp_total")
        [failure] = check_values(dataset.with_columns(wrong))
        assert failure.startswith("emp_total: 1 occupation group-months")
        assert "2 in 2020-Mar" in failure


def test_total_without_women_is_at_least_men(dataset: pl.DataFrame) -> None:
    """Men only is what the total must not be lower than."""
    women = pl.when(~in_month("2020-Mar")).then("emp_count").alias("emp_count")
    fewer = dataset.with_columns(women)
    too_low = pl.when(pl.col("month") != "2020-Mar").then("emp_total").otherwise(1.0)
    assert not [f for f in check_values(fewer) if f.startswith("emp_total")]
    low = check_values(fewer.with_columns(too_low.alias("emp_total")))
    assert [f for f in low if f.startswith("emp_total: 9 occupation group-months")]


def in_month(month: str) -> pl.Expr:
    """Select women in the largest group, which SCB does not suppress, in one month."""
    row = {"code_1": "2", "sex": "women", "month": month}
    return pl.all_horizontal(pl.col(name) == value for name, value in row.items())


def test_changes_empty_at_the_start_of_a_year_fail(dataset: pl.DataFrame) -> None:
    """Changes that stop at each January, as they once did, are reported."""
    january = pl.col("month").str.ends_with("Jan")
    broken = dataset.with_columns(pl.when(~january).then("chg_1m").alias("chg_1m"))
    [failure] = check_values(broken)
    assert failure.startswith("chg_1m: ")
    assert "1 men 2016-Jan: None, expected" in failure


@pytest.mark.parametrize("column", ["chg_3m", "pct_chg_6m"])
def test_wrong_changes_fail(dataset: pl.DataFrame, column: str) -> None:
    """A wrong change is reported, and so is one without an earlier month."""
    later, first = in_month("2020-Jan"), in_month("2015-Jan")
    wrong = pl.when(later | first).then(0.5).otherwise(column).alias(column)
    [failure] = check_values(dataset.with_columns(wrong))
    assert failure.startswith(f"{column}: 2 rows")
    assert "2 women 2015-Jan: 0.5, expected None" in failure
    assert "2 women 2020-Jan: 0.5, expected" in failure


def test_percent_change_from_zero_must_be_missing(dataset: pl.DataFrame) -> None:
    """After a month with zero jobs there is a change, but no percentage."""
    zero = pl.when(in_month("2020-Jan")).then(0.0).otherwise("emp_count")
    failures = check_values(dataset.with_columns(zero.alias("emp_count")))
    [failure] = [f for f in failures if f.startswith("pct_chg_1m")]
    assert "expected -100.0" in failure
    assert failure.endswith("expected None)")


def test_missing_scores_fail(dataset: pl.DataFrame) -> None:
    """A lost score is reported, also by its percentile and level."""
    kept = pl.col("code_1") != "3"
    broken = dataset.with_columns(
        pl.when(kept).then("daioe_allapps_wavg").alias("daioe_allapps_wavg")
    )
    differs = "null pattern differs from daioe_allapps_wavg"
    rows = dataset.filter(~kept).height
    assert check_values(broken) == [
        f"pctl_daioe_allapps_wavg: {differs} in {rows} rows",
        f"daioe_allapps_Level_Exposure: {differs} in {rows} rows",
        f"daioe_allapps_wavg: {rows} rows have no score",
    ]


def test_older_dataset_fails(dataset: pl.DataFrame) -> None:
    """A dataset without the deployed data's latest month fails."""
    latest = dataset["month"][-1]
    [gone, older] = check_against_previous(
        dataset.filter(pl.col("month") != latest), dataset
    )
    assert gone == "18 deployed rows are missing"
    assert older.endswith(f"older than the deployed {latest}")


def test_new_months_and_figures_pass(dataset: pl.DataFrame) -> None:
    """A new month may appear, and a suppressed figure may be published."""
    latest = dataset["month"][-1]
    figure = pl.when(~in_month("2020-Mar")).then("emp_count").alias("emp_count")
    earlier = dataset.filter(pl.col("month") != latest).with_columns(figure)
    assert check_against_previous(dataset, earlier) == []


def test_lost_employment_needs_acceptance(dataset: pl.DataFrame) -> None:
    """A deployed figure may only go missing if a person accepts it."""
    figure = pl.when(~in_month("2020-Mar")).then("emp_count").alias("emp_count")
    fewer = dataset.with_columns(figure)
    [failure] = check_against_previous(fewer, dataset)
    assert failure.startswith("lost employment: 1 rows have no emp_count")
    assert "2 women 2020-Mar" in failure
    assert check_against_previous(fewer, dataset, accept_revisions=True) == []

    march = pl.col("month") == "2020-Mar"
    no_total = dataset.with_columns(
        pl.when(~march).then("emp_total").alias("emp_total")
    )
    [failure] = check_against_previous(no_total, dataset)
    assert failure.startswith("lost employment: 18 rows have no emp_total")


def test_lost_scores_fail(dataset: pl.DataFrame) -> None:
    """Scores may not disappear; new ones may appear."""
    fewer = dataset.with_columns(
        pl.when(pl.col("code_1") != "3")
        .then("daioe_genai_avg")
        .alias("daioe_genai_avg")
    )
    [failure] = check_against_previous(fewer, dataset)
    assert failure.startswith("1 columns lack scores")
    assert "daioe_genai_avg (" in failure
    assert check_against_previous(dataset, fewer) == []


def test_last_observed_year_may_not_go_back(dataset: pl.DataFrame) -> None:
    """Fewer observed DAIOE years than deployed fail, and so do none at all."""
    observed = dataset.filter(~pl.col("daioe_carried_forward"))["year"].max()
    for first_carried, message in (
        (2016, f"last observed DAIOE year 2015 is older than the deployed {observed}"),
        (2015, "no year has observed DAIOE scores"),
    ):
        carried = dataset.with_columns(
            (pl.col("year") >= first_carried).alias("daioe_carried_forward")
        )
        assert check_against_previous(carried, dataset) == [message]


def test_deployed_data_of_the_old_pipeline_can_be_compared(
    dataset: pl.DataFrame,
) -> None:
    """The old datasets lack two columns, or have the flag as a number."""
    flag = pl.col("daioe_carried_forward")
    without = dataset.drop("daioe_carried_forward", "emp_total")
    number = dataset.with_columns(flag.cast(pl.Float64))
    older = dataset.with_columns(flag | (pl.col("year") > 2020))
    assert check_against_previous(dataset, without) == []
    assert check_against_previous(dataset, number) == []
    [failure] = check_against_previous(older, number)
    assert failure.startswith("last observed DAIOE year 2020 is older")


def revise(dataset: pl.DataFrame, factor: float) -> pl.DataFrame:
    """Return the dataset with group 2 multiplied by a factor in one month."""
    group = (pl.col("code_1") == "2") & (pl.col("month") == "2020-Mar")
    revised = pl.when(group).then(pl.col("emp_count") * factor).otherwise("emp_count")
    return dataset.with_columns(revised.alias("emp_count"))


def test_large_revisions_need_acceptance(dataset: pl.DataFrame) -> None:
    """A change above 10% fails in either direction unless it is accepted."""
    for factor, change in ((2, "+100%"), (0.8, "-20%")):
        revised = revise(dataset, factor)
        [failure] = check_against_previous(revised, dataset)
        assert "in 1 occupation group-months" in failure
        assert "2 in 2020-Mar" in failure
        assert change in failure
        assert check_against_previous(revised, dataset, accept_revisions=True) == []
    assert check_against_previous(revise(dataset, 1.05), dataset) == []


def test_command_line_accepts_revisions(
    dataset: pl.DataFrame, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The flag decides whether a consistently revised dataset passes."""
    dataset.write_parquet(tmp_path / "new.parquet")
    revise(dataset, 0.5).write_parquet(tmp_path / "old.parquet")

    command = ["validate.py", f"{tmp_path}/new.parquet"]
    command += ["--previous", f"{tmp_path}/old.parquet"]
    monkeypatch.setattr(sys, "argv", command)
    with pytest.raises(SystemExit) as stopped:
        main()
    assert stopped.value.code == 1

    monkeypatch.setattr(sys, "argv", [*command, "--accept-revisions"])
    main()
