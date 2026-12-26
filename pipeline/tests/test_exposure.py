"""Tests for daioe.exposure."""

import polars as pl
import pytest

from daioe.exposure import extend_daioe_years, select_scores


@pytest.fixture
def yearly_lf() -> pl.LazyFrame:
    """Two rows (sexes) per occupation in the yearly dataset, at two levels."""
    return pl.LazyFrame(
        {
            "level": ["SSYK1", "SSYK1", "SSYK1", "SSYK1", "SSYK2"],
            "ssyk_code": ["1", "1", "2", "2", "11"],
            "year": [2024] * 5,
            "sex": ["men", "women", "men", "women", "men"],
            "count": [1, 2, 3, 4, 5],
            "weight_sum": [3, 3, 7, 7, 5],
            "daioe_x_wavg": [0.1, 0.1, float("nan"), float("nan"), 0.9],
            "pctl_daioe_x_wavg": [100.0, 100.0, None, None, 50.0],
        },
    )


def test_select_scores_takes_the_one_digit_groups(yearly_lf: pl.LazyFrame) -> None:
    """Each SSYK1 group has one row a year, and NaN counts as missing."""
    out = select_scores(yearly_lf).sort("ssyk_code").collect()

    assert out.columns == [
        "ssyk_code",
        "year",
        "weight_sum",
        "daioe_x_wavg",
        "pctl_daioe_x_wavg",
    ]
    assert out.rows() == [("1", 2024, 3, 0.1, 100.0), ("2", 2024, 7, None, None)]


def test_extend_repeats_the_last_year() -> None:
    """Years SCB has and DAIOE lacks get the last DAIOE year's scores."""
    scores = pl.LazyFrame(
        {"ssyk_code": ["1", "1"], "year": [2023, 2024], "daioe_x_wavg": [0.1, 0.2]}
    )

    longer = extend_daioe_years(scores, pl.LazyFrame({"year": [2015, 2026]}))
    same = extend_daioe_years(scores, pl.LazyFrame({"year": [2015, 2024]}))

    assert longer.sort("year").select("year", "daioe_x_wavg").collect().rows() == [
        (2023, 0.1),
        (2024, 0.2),
        (2025, 0.2),
        (2026, 0.2),
    ]
    assert same.collect().equals(scores.collect())
