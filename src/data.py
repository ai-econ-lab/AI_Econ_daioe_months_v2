"""Load the dataset and derive the input choices the app uses."""

from pathlib import Path

import polars as pl

BASE_DIR = Path(__file__).resolve().parent.parent
MD_DIR = BASE_DIR / "md_files"


def add_totals(df: pl.DataFrame) -> pl.DataFrame:
    """
    Add a gender "All" with SCB's own totals and their changes.

    SCB also publishes the total in months when the figure for men or women is too
    uncertain to publish, so adding up the two would be too low.

    Parameters
    ----------
    df : pl.DataFrame
        The dataset, where ``emp_total`` is the same for both genders. Each
        occupation has every month.

    Returns
    -------
    pl.DataFrame
        Input rows, followed by one row per occupation and month for "All".

    """
    total = pl.col("emp_total")
    changes = []
    for lag in (1, 3, 6):
        earlier = total.shift(lag).over("occupation", order_by="month_date")
        changes += [
            (total - earlier).alias(f"chg_{lag}m"),
            ((total / earlier.replace(0, None) - 1) * 100).alias(f"pct_chg_{lag}m"),
        ]
    totals = (
        df.unique(["occupation", "month_date"], keep="first", maintain_order=True)
        .with_columns(pl.lit("All").alias("gender"), total.alias("emp_count"))
        .with_columns(changes)
    )
    return pl.concat([df, totals])


_df: pl.DataFrame = (
    pl.read_parquet(BASE_DIR / "data" / "scb_months_lvl1.parquet")
    .rename({"sex": "gender"})
    .with_columns(pl.col("month").str.to_date("%Y-%b").alias("month_date"))
)
# The dataset itself, for the Download tab; the other tabs also need the totals.
full_lf: pl.LazyFrame = _df.lazy()
lf: pl.LazyFrame = add_totals(_df).lazy()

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
