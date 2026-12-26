"""Polars queries behind the app's charts and tables, without any UI."""

import polars as pl

from .constants import (
    AI_LEVEL_COLS,
    AI_PCTL_COLS,
    AI_WAVG_COLS,
    EXPOSURE_LABELS,
    METRICS,
)


def _sum_or_null(column: str) -> pl.Expr:
    """Sum a column, giving null (not 0) when the whole group is null."""
    return pl.when(pl.col(column).is_not_null().any()).then(pl.col(column).sum())


def _percent_change(lag: int) -> pl.Expr:
    """Turn a group's summed change into a percentage of its earlier count."""
    change = pl.col(f"chg_{lag}m")
    earlier = pl.col("emp_count") - change
    return pl.when(earlier != 0).then(change / earlier * 100)


def sum_employment(
    lf: pl.LazyFrame,
    by: str,
    lags: tuple[int, ...] = (1,),
) -> pl.LazyFrame:
    """
    Sum monthly employment by group and work out its change over 1, 3 or 6 months.

    Percentages come from the summed counts, not from averaging the rows'
    own percentages. A month that SCB suppresses for the whole group is null.

    Parameters
    ----------
    lf : pl.LazyFrame
        Dataset rows with ``emp_count`` and ``chg_<lag>m`` columns.
    by : str
        Column to group by, next to the month.
    lags : tuple[int, ...]
        Number of months to look back.

    Returns
    -------
    pl.LazyFrame
        The group column, ``year``, ``month``, ``month_date``, ``emp_count``,
        and ``chg_<lag>m`` and ``pct_chg_<lag>m`` for every lag.

    """
    return (
        lf.group_by(by, "year", "month", "month_date")
        .agg(
            _sum_or_null("emp_count"),
            *[_sum_or_null(f"chg_{lag}m") for lag in lags],
        )
        .with_columns(_percent_change(lag).alias(f"pct_chg_{lag}m") for lag in lags)
        .sort(by, "month_date")
    )


def _latest_month(rows: pl.LazyFrame) -> pl.LazyFrame:
    """Sum employment per occupation for the last month in the rows."""
    last = pl.col("month_date").max().over("occupation")
    return sum_employment(
        rows.filter(pl.col("month_date") == last),
        "occupation",
        lags=(1, 3, 6),
    )


def _trend(
    rows: pl.LazyFrame,
    by: str,
    year_range: tuple[int, int],
    *,
    smooth: bool,
) -> pl.LazyFrame:
    """
    Get monthly employment per group, as a 3-month moving average if asked.

    The average is taken before the years are filtered, so the first months in
    the range also use the months before them.
    """
    trend = sum_employment(rows, by)
    if smooth:
        trend = trend.with_columns(
            pl.col("emp_count", "pct_chg_1m")
            .rolling_mean(window_size=3, min_samples=1)
            .over(by, order_by="month_date"),
        )
    return trend.filter(pl.col("year").is_between(*year_range))


def _exposure_by_domain(row: dict[str, float | None]) -> pl.DataFrame:
    """
    Turn one occupation's exposure columns into one row per AI sub-domain.

    Sub-domains without a score that year are left out, not shown as zero.
    """
    columns = zip(
        METRICS.values(),
        AI_WAVG_COLS,
        AI_LEVEL_COLS,
        AI_PCTL_COLS,
        strict=True,
    )
    return (
        pl.DataFrame(
            [
                {
                    "domain": domain,
                    "score": row[score],
                    "level": row[level],
                    "level_label": EXPOSURE_LABELS.get(row[level]),
                    "percentile": row[percentile],
                }
                for domain, score, level, percentile in columns
            ],
            schema_overrides={
                "score": pl.Float64,
                "level": pl.Float64,
                "percentile": pl.Float64,
            },
        )
        .drop_nulls(["score", "percentile"])
        .with_columns(pl.col("level").cast(pl.Int64))
        .sort("score")
    )


def get_occ_core(
    lf: pl.LazyFrame,
    occupation: str,
    year: int,
) -> tuple[dict | None, pl.DataFrame]:
    """
    Get one occupation's latest employment and AI exposure for a year.

    Parameters
    ----------
    lf : pl.LazyFrame
        The app's dataset.
    occupation, year
        The selected occupation name and year.

    Returns
    -------
    tuple[dict | None, pl.DataFrame]
        The year's last month (``month``, ``emp_count``, ``pct_chg_1m``,
        ``pct_chg_3m`` and more), or None without data; and the exposure with
        columns ``domain``, ``score``, ``level``, ``level_label`` and
        ``percentile``.

    """
    rows = lf.filter(pl.col("occupation") == occupation, pl.col("year") == year)
    summary, exposure = pl.collect_all(
        [
            _latest_month(rows),
            rows.select(AI_WAVG_COLS + AI_LEVEL_COLS + AI_PCTL_COLS).head(1),
        ],
    )
    if summary.is_empty():
        return None, pl.DataFrame()
    return (
        summary.row(0, named=True),
        _exposure_by_domain(exposure.row(0, named=True)),
    )


def get_occ_employment(
    lf: pl.LazyFrame,
    occupation: str,
    year_range: tuple[int, int],
    extra_genders: tuple[str, ...] = (),
    *,
    smooth: bool = False,
) -> pl.DataFrame:
    """
    Get one occupation's monthly employment, with optional lines per gender.

    Parameters
    ----------
    lf : pl.LazyFrame
        The app's dataset.
    occupation : str
        The selected occupation name.
    year_range : tuple[int, int]
        First and last year to include.
    extra_genders : tuple[str, ...]
        Genders to add as separate series next to the total.
    smooth : bool
        Whether to use a 3-month moving average.

    Returns
    -------
    pl.DataFrame
        The columns of ``sum_employment``, where ``gender`` is "All" for the
        total and for example "Women" for an extra series.

    """
    rows = lf.filter(pl.col("occupation") == occupation)
    series = pl.concat(
        [
            rows.with_columns(pl.lit("All").alias("gender")),
            rows.filter(pl.col("gender").is_in(extra_genders)).with_columns(
                pl.col("gender").str.to_titlecase(),
            ),
        ],
    )
    return _trend(series, "gender", year_range, smooth=smooth).collect()


def _compared_rows(
    lf: pl.LazyFrame,
    occupations: list[str],
    gender: str,
) -> pl.LazyFrame:
    """Keep the selected occupations and gender, where "All" keeps both genders."""
    rows = lf.filter(pl.col("occupation").is_in(occupations))
    return rows if gender == "All" else rows.filter(pl.col("gender") == gender)


def get_comparison_employment(
    lf: pl.LazyFrame,
    occupations: list[str],
    gender: str,
    year_range: tuple[int, int],
    *,
    smooth: bool = False,
) -> pl.DataFrame:
    """Get monthly employment per occupation; see ``get_occ_employment``."""
    rows = _compared_rows(lf, occupations, gender)
    return _trend(rows, "occupation", year_range, smooth=smooth).collect()


def get_comp_year_data(
    lf: pl.LazyFrame,
    occupations: list[str],
    year: int,
    gender: str,
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """
    Get the latest employment and the AI exposure of several occupations.

    Parameters
    ----------
    lf : pl.LazyFrame
        The app's dataset.
    occupations, year
        The selected occupation names and year.
    gender : str
        A gender, or "All"; does not affect AI exposure.

    Returns
    -------
    tuple[pl.DataFrame, pl.DataFrame]
        Employment and its 1, 3 and 6-month changes in the year's last month,
        and the AI percentile ranks, each with ``occupation``.

    """
    rows = _compared_rows(lf, occupations, gender).filter(pl.col("year") == year)
    return tuple(
        pl.collect_all(
            [
                _latest_month(rows).select(
                    "occupation",
                    "emp_count",
                    *[f"pct_chg_{lag}m" for lag in (1, 3, 6)],
                ),
                rows.select("occupation", *AI_PCTL_COLS).unique().sort("occupation"),
            ],
        ),
    )
