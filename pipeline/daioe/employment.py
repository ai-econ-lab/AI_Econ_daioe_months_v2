"""Prepare SCB employment: monthly counts and their changes."""

import polars as pl

from daioe.config import BOTH_SEXES, CHANGE_MONTHS


def prepare_employment(scb_lf: pl.LazyFrame) -> pl.LazyFrame:
    """
    Turn SCB's text into numbers and dates, without the military.

    Military occupations (codes starting with 0) have no DAIOE scores. SCB's total
    of men and women becomes a column, so adding up the rows counts nobody twice.

    Parameters
    ----------
    scb_lf : pl.LazyFrame
        Output of the SCB stage: ``code_1``, ``sex``, ``month``, ``value`` and
        ``occupation``.

    Returns
    -------
    pl.LazyFrame
        One row per occupation, sex and month, with ``year``, ``date`` and
        ``emp_count`` in thousands, and ``emp_total`` for both sexes, repeated on
        the rows of men and women. Both are null where SCB suppressed them.

    """
    date = pl.col("month").str.to_date("%Y-%b")
    value = pl.col("value").cast(pl.Float64, strict=False)
    is_total = pl.col("sex") == BOTH_SEXES
    return (
        scb_lf.filter(~pl.col("code_1").str.starts_with("0"))
        .with_columns(date.dt.year().cast(pl.Int64).alias("year"), date.alias("date"))
        .group_by("code_1", "sex", "month", "occupation", "year", "date")
        .agg(
            # The sum of only suppressed values would be 0 and look like a fall
            # of 100%, so it is null instead. Rounding removes the noise of
            # adding floats in a varying order, which would change the file.
            pl.when(value.count() > 0).then(value.sum()).round(6).alias("emp_count")
        )
        .with_columns(
            pl.col("emp_count")
            .filter(is_total)
            .first()
            .over("code_1", "month")
            .alias("emp_total")
        )
        .filter(~is_total)
    )


def add_changes(employment: pl.LazyFrame) -> pl.LazyFrame:
    """
    Add employment changes over 1, 3 and 6 months, in thousands and in percent.

    A change is null if either month has no figure. The percent change is also
    null if the earlier figure is zero. Each group's months must be consecutive.

    Parameters
    ----------
    employment : pl.LazyFrame
        Monthly employment from ``prepare_employment``.

    Returns
    -------
    pl.LazyFrame
        Input frame with ``chg_1m``, ``chg_3m``, ``chg_6m``, ``pct_chg_1m``,
        ``pct_chg_3m`` and ``pct_chg_6m``.

    """
    count = pl.col("emp_count")
    prior = {
        # Not by year: January is compared with months of the year before.
        months: count.shift(months).over("code_1", "sex", "occupation", order_by="date")
        for months in CHANGE_MONTHS
    }
    return employment.with_columns(
        *[(count - prior[m]).alias(f"chg_{m}m") for m in CHANGE_MONTHS],
        *[
            ((count / prior[m].replace(0, None) - 1) * 100).alias(f"pct_chg_{m}m")
            for m in CHANGE_MONTHS
        ],
    )
