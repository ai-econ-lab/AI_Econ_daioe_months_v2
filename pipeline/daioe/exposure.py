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
        One row per ``ssyk_code`` and ``year``, with ``weight_sum`` and all
        ``daioe_*`` and ``pctl_daioe_*`` columns.

    """
    scores = cs.starts_with("daioe_", "pctl_daioe_")
    return (
        daioe_lf.filter(pl.col("level") == SSYK_LEVEL)
        # NaN would make every average NaN, so treat it as missing.
        .with_columns((scores & cs.float()).fill_nan(None))
        .group_by("ssyk_code", "year")
        .agg(
            pl.col("weight_sum").mean().cast(pl.Int64),
            cs.starts_with("daioe_").mean(),
            cs.starts_with("pctl_daioe_").mean(),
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
        Scores through the latest SCB year.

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
        .select(scores.collect_schema().names())
    )
    return pl.concat([scores, extension], how="vertical")
