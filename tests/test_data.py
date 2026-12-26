"""Tests for the dataset the app loads and the input choices."""

import polars as pl

from src import data
from src.constants import FIRST_COLS


def test_one_row_per_occupation_gender_and_month() -> None:
    """Nothing is counted twice when genders are added up."""
    keys = data.lf.select("occupation", "gender", "month_date").collect()
    assert not keys.is_duplicated().any()
    assert keys["month_date"].null_count() == 0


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
