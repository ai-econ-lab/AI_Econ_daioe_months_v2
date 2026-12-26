"""Prepare the DAIOE scores: occupation groups and year coverage."""

import polars as pl
import polars.selectors as cs

from common import log
from daioe.config import SSYK_LEVEL


def select_scores(daioe_lf: pl.LazyFrame) -> pl.LazyFrame:
    """
    Take the scores of the 1-digit occupations from the yearly dataset.

    That dataset repeats each score for every age band and sex, so the average
    over those rows is the score itself.

    Parameters
    ----------
    daioe_lf : pl.LazyFrame
        The yearly app's published dataset, at all SSYK levels.

    Returns
    -------
    pl.LazyFrame
        One row per ``ssyk_code`` and ``year``, with ``weight_sum``, all
        ``daioe_*`` and ``pctl_daioe_*`` scores, and ``daioe_carried_forward``,
        which is true for years whose scores the yearly pipeline repeated.

    """
    # Numeric columns only: daioe_carried_forward is true or false, not a score.
    scores = cs.starts_with("daioe_") & cs.numeric()
    percentiles = cs.starts_with("pctl_daioe_")
    return (
        daioe_lf.filter(pl.col("level") == SSYK_LEVEL)
        # NaN would make every average NaN, so treat it as missing.
        .with_columns(((scores | percentiles) & cs.float()).fill_nan(None))
        .group_by("ssyk_code", "year")
        .agg(
            pl.col("weight_sum").mean().cast(pl.Int64),
            scores.mean(),
            percentiles.mean(),
            pl.col("daioe_carried_forward").any(ignore_nulls=False),
        )
    )


def extend_daioe_years(
    scores: pl.LazyFrame,
    employment: pl.LazyFrame,
) -> pl.LazyFrame:
    """
    Repeat the last year's scores for later years that SCB already covers.

    SCB publishes every month, and DAIOE has fewer years. Without this, the most
    recent employment would have no scores.

    Parameters
    ----------
    scores : pl.LazyFrame
        Yearly scores from ``select_scores``.
    employment : pl.LazyFrame
        Monthly employment, used only to find the latest year.

    Returns
    -------
    pl.LazyFrame
        Scores through the latest SCB year, with ``daioe_carried_forward`` true
        for the added years.

    """
    daioe_max = scores.select(pl.max("year")).collect().item()
    scb_max = employment.select(pl.max("year")).collect().item()
    missing = list(range(daioe_max + 1, scb_max + 1))

    if not missing:
        return scores

    log(f"Extend DAIOE: carrying {daioe_max} values forward to cover {missing}")
    extension = (
        scores.filter(pl.col("year") == daioe_max)
        .drop("year")
        .join(pl.LazyFrame({"year": missing}), how="cross")
        .with_columns(daioe_carried_forward=True)
        .select(scores.collect_schema().names())
    )
    return pl.concat([scores, extension], how="vertical")
