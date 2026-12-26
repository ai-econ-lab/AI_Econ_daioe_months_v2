"""Load the dataset and derive the input choices the app uses."""

from pathlib import Path

import polars as pl

BASE_DIR = Path(__file__).resolve().parent.parent
MD_DIR = BASE_DIR / "md_files"

_df: pl.DataFrame = (
    pl.read_parquet(BASE_DIR / "data" / "scb_months_lvl1.parquet")
    .rename({"sex": "gender"})
    .with_columns(pl.col("month").str.to_date("%Y-%b").alias("month_date"))
)
lf: pl.LazyFrame = _df.lazy()

OCCUPATIONS: list[str] = _df["occupation"].unique().sort().to_list()
GENDER_CHOICES: dict[str, str] = {
    gender: gender.capitalize() for gender in _df["gender"].unique().sort()
}

YEARS: list[int] = _df["year"].unique().sort().to_list()
YEAR_MIN, YEAR_MAX = YEARS[0], YEARS[-1]
# Year range the employment charts start with.
RECENT_YEARS: tuple[int, int] = (max(YEAR_MIN, YEAR_MAX - 3), YEAR_MAX)
# Later years repeat this year's AI scores.
LAST_AI_YEAR: int = _df.filter(~pl.col("daioe_carried_forward"))["year"].max()

_months = _df.sort("month_date")["month"]
MONTH_EARLIEST, MONTH_LATEST = _months[0], _months[-1]

INTRO_MD: str = (MD_DIR / "intro.md").read_text(encoding="utf-8")
ABOUT_MD: str = (
    (MD_DIR / "about.md")
    .read_text(encoding="utf-8")
    .format(
        MONTH_EARLIEST=MONTH_EARLIEST,
        MONTH_LATEST=MONTH_LATEST,
        LAST_AI_YEAR=LAST_AI_YEAR,
    )
)
