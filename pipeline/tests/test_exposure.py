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
            "daioe_carried_forward": [True, True, True, True, True],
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
        "daioe_carried_forward",
    ]
    assert out.rows() == [
        ("1", 2024, 3, 0.1, 100.0, True),
        ("2", 2024, 7, None, None, True),
    ]


def test_extend_repeats_the_last_year() -> None:
    """Added years get the last DAIOE year's scores and are marked as copies."""
    scores = pl.LazyFrame(
        {
            "ssyk_code": ["1", "1"],
            "year": [2023, 2024],
            "daioe_x_wavg": [0.1, 0.2],
            "daioe_carried_forward": [False, False],
        }
    )

    longer = extend_daioe_years(scores, pl.LazyFrame({"year": [2015, 2026]}))
    same = extend_daioe_years(scores, pl.LazyFrame({"year": [2015, 2024]}))

    assert longer.sort("year").collect().drop("ssyk_code").rows() == [
        (2023, 0.1, False),
        (2024, 0.2, False),
        (2025, 0.2, True),
        (2026, 0.2, True),
    ]
    assert same.collect().equals(scores.collect())
