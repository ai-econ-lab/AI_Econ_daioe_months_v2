"""Tests for the dataset the app loads and the input choices."""

from datetime import date

import polars as pl
import pytest

from src import data
from src.constants import FIRST_COLS


def test_totals_come_from_scb_not_from_the_sum() -> None:
    """The total and its changes ignore that women are suppressed in one month."""
    months = [date(2023, 12, 1), date(2024, 1, 1), date(2024, 2, 1)]
    df = pl.DataFrame(
        {
            "occupation": ["Cooks"] * 6,
            "gender": ["men"] * 3 + ["women"] * 3,
            "month_date": months * 2,
            "emp_count": [50.0, 52.0, 51.0, 30.0, None, 33.0],
            "emp_total": [80.0, 72.0, 84.0] * 2,
        },
    ).with_columns(
        pl.lit(None, pl.Float64).alias(f"{prefix}_{lag}m")
        for prefix in ("chg", "pct_chg")
        for lag in (1, 3, 6)
    )
    both = data.add_totals(df)
    assert both.head(6).equals(df)
    total = both.filter(gender="All")
    assert total["emp_count"].to_list() == [80, 72, 84]
    assert total["chg_1m"].to_list() == [None, -8, 12]
    assert total["pct_chg_1m"].to_list() == [
        None,
        pytest.approx(-10),
        pytest.approx(100 / 6),
    ]
    assert total["chg_3m"].null_count() == 3


def test_every_month_has_a_total() -> None:
    """SCB publishes the total also when a gender is suppressed."""
    totals = data.lf.filter(pl.col("gender") == "All").collect()
    assert totals.height == data.full_lf.collect().height / 2
    assert totals["emp_count"].null_count() == 0


def test_one_row_per_occupation_gender_and_month() -> None:
    """Nothing is counted twice when the downloaded rows are added up."""
    keys = data.full_lf.select("occupation", "gender", "month_date").collect()
    assert not keys.is_duplicated().any()
    assert keys["month_date"].null_count() == 0
    assert set(keys["gender"]) == {"men", "women"}


def test_exposure_is_the_same_within_a_year() -> None:
    """The AI scores belong to an occupation and year, not to a month or gender."""
    scores = data.lf.select("occupation", "year", pl.col("^.*daioe_.*$")).unique()
    assert scores.collect().height == len(data.OCCUPATIONS) * len(data.YEARS)


def test_choices_match_the_data() -> None:
    """The choices cover the data, and the first columns of the table exist."""
    assert len(data.OCCUPATIONS) == 9
    assert data.GENDER_CHOICES == {"men": "Men", "women": "Women"}
    assert data.YEARS == list(range(data.YEAR_MIN, data.YEAR_MAX + 1))
    assert data.YEAR_MIN <= data.RECENT_YEARS[0] <= data.RECENT_YEARS[1]
    assert set(FIRST_COLS) <= set(data.lf.collect_schema().names())


def test_last_ai_year_is_followed_by_copies() -> None:
    """Years after the last DAIOE year are marked as carried forward."""
    marks = data.lf.select("year", "daioe_carried_forward").unique().collect()
    expected = marks["year"] > data.LAST_AI_YEAR
    assert marks["daioe_carried_forward"].to_list() == expected.to_list()


def test_months_are_in_calendar_order() -> None:
    """The first and last month follow the dates, not the alphabet."""
    assert f"{data.YEAR_MIN}-Jan" == data.MONTH_EARLIEST
    dates = data.lf.filter(pl.col("month") == data.MONTH_LATEST).collect()
    assert dates["month_date"][0] == data.lf.collect()["month_date"].max()


def test_about_text_is_filled_in() -> None:
    """The About page shows the months and years, not the placeholders."""
    assert "{" not in data.ABOUT_MD
    assert f"{data.MONTH_EARLIEST} to {data.MONTH_LATEST}" in data.ABOUT_MD
    assert f"{data.LAST_AI_YEAR} is the last year with DAIOE scores" in data.ABOUT_MD
