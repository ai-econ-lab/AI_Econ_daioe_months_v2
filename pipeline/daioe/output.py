"""Join employment and scores into the final table."""

import polars as pl


def build_panel(employment: pl.LazyFrame, scores: pl.LazyFrame) -> pl.LazyFrame:
    """
    Join the yearly scores onto monthly employment and put the rows in order.

    Parameters
    ----------
    employment : pl.LazyFrame
        Monthly employment with changes, from ``add_changes``.
    scores : pl.LazyFrame
        Yearly scores by ``ssyk_code`` and ``year``.

    Returns
    -------
    pl.LazyFrame
        Every employment row, with null scores where its year has none.

    Raises
    ------
    polars.exceptions.ComputeError
        On collect, if an occupation has two rows of scores for one year.

    """
    return (
        employment.join(
            scores,
            left_on=["code_1", "year"],
            right_on=["ssyk_code", "year"],
            how="left",
            validate="m:1",
        )
        # A join does not keep the row order. With a fixed order, identical data
        # gives an identical file. By date, because month names sort wrongly.
        .sort("code_1", "sex", "occupation", "date")
        .drop("date")
    )
