"""Tests for daioe.output."""

from datetime import date

import polars as pl
import pytest

from daioe.output import build_panel


@pytest.fixture
def employment() -> pl.LazyFrame:
    """Two groups and months, listed in the opposite of the output's order."""
    return pl.LazyFrame(
        {
            "code_1": ["2", "1", "1", "1"],
            "sex": ["men", "women", "men", "men"],
            "month": ["2015-Jan", "2015-Jan", "2015-Apr", "2015-Jan"],
            "occupation": ["B", "A", "A", "A"],
            "year": [2015] * 4,
            "date": [
                date(2015, 1, 1),
                date(2015, 1, 1),
                date(2015, 4, 1),
                date(2015, 1, 1),
            ],
            "emp_count": [4.0, 3.0, 2.0, 1.0],
        },
    )


@pytest.fixture
def scores() -> pl.LazyFrame:
    """Scores for one of the two groups."""
    return pl.LazyFrame({"ssyk_code": ["1"], "year": [2015], "daioe_x_wavg": [0.5]})


def test_panel_keeps_every_row_in_a_fixed_order(
    employment: pl.LazyFrame, scores: pl.LazyFrame
) -> None:
    """Rows follow occupation, sex and date, also without a score."""
    out = build_panel(employment, scores).collect()

    assert out.columns == [
        "code_1",
        "sex",
        "month",
        "occupation",
        "year",
        "emp_count",
        "daioe_x_wavg",
    ]
    assert out.select("code_1", "sex", "month", "daioe_x_wavg").rows() == [
        ("1", "men", "2015-Jan", 0.5),
        ("1", "men", "2015-Apr", 0.5),
        ("1", "women", "2015-Jan", 0.5),
        ("2", "men", "2015-Jan", None),
    ]


def test_panel_rejects_duplicate_scores(
    employment: pl.LazyFrame, scores: pl.LazyFrame
) -> None:
    """Duplicate score rows raise an error instead of duplicating employment."""
    with pytest.raises(pl.exceptions.ComputeError):
        build_panel(employment, pl.concat([scores, scores])).collect()
