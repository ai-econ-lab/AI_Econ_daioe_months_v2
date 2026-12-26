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


@pytest.mark.parametrize("column", ["emp_count", "daioe_allapps_wavg"])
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
    first = pl.int_range(pl.len()) == 0
    negative = dataset.with_columns(
        pl.when(first).then(-1.0).otherwise(count).alias("emp_count")
    )
    tripled = dataset.with_columns(count * 2.7)
    assert "emp_count has negative values" in check_values(negative)
    assert any("total employment outside" in f for f in check_values(tripled))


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
    failures = check_against_previous(
        dataset.filter(pl.col("month") != latest), dataset
    )
    assert any(f"older than the deployed {latest}" in f for f in failures)


def test_command_line_fails_on_a_broken_dataset(
    dataset: pl.DataFrame, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The exit code decides whether the workflow goes on."""
    dataset.write_parquet(tmp_path / "old.parquet")
    dataset.drop("daioe_genai_avg").write_parquet(tmp_path / "new.parquet")

    monkeypatch.setattr(sys, "argv", ["validate.py", f"{tmp_path}/new.parquet"])
    main()
    monkeypatch.setattr(
        sys, "argv", [*sys.argv, "--previous", f"{tmp_path}/old.parquet"]
    )
    with pytest.raises(SystemExit) as stopped:
        main()
    assert stopped.value.code == 1
