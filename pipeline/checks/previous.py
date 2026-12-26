"""Compare a new dataset with the deployed one."""

import polars as pl
import polars.selectors as cs

from checks import CARRIED_FORWARD, DATE, EXAMPLES, KEY, REQUIRED

# Largest relative change in the employment of an occupation group, in a month
# already deployed, that passes without a person accepting it.
MAX_REVISION = 0.10
HOW_TO_ACCEPT = (
    'If SCB revised its figures, start the workflow "Update the data" by hand '
    'with "Accept revised employment" ticked (--accept-revisions)'
)


def last_observed_year(df: pl.DataFrame) -> int | None:
    """
    Return the last year with DAIOE scores of its own, if that is known.

    The cast is for datasets from before this pipeline: they lack the column, or
    have it as 0.0 and 1.0.
    """
    if CARRIED_FORWARD not in df.columns:
        return None
    return df.filter(~pl.col(CARRIED_FORWARD).cast(pl.Boolean))["year"].max()


def check_scores(df: pl.DataFrame, previous: pl.DataFrame) -> list[str]:
    """Check that no deployed score or observed DAIOE year has been lost."""
    failures = []

    scores = [
        column
        for column in previous.select(cs.starts_with("daioe_", "pctl_daioe_")).columns
        if column in df.columns and column != CARRIED_FORWARD
    ]
    matched = previous.select(*KEY, *scores).join(
        df.select(*KEY, *scores), on=KEY, suffix="_new"
    )
    counts = matched.select(
        (pl.col(score).is_not_null() & pl.col(f"{score}_new").is_null())
        .sum()
        .alias(score)
        for score in scores
    ).row(0, named=True)
    lost = [f"{score} ({rows} rows)" for score, rows in counts.items() if rows]
    if lost:
        more = len(lost) - EXAMPLES
        failures.append(
            f"{len(lost)} columns lack scores the deployed data have: "
            + ", ".join(lost[:EXAMPLES])
            + (f" and {more} more" if more > 0 else "")
        )

    last_year, deployed_last_year = last_observed_year(df), last_observed_year(previous)
    if last_year is None:
        failures.append("no year has observed DAIOE scores")
    elif deployed_last_year is not None and last_year < deployed_last_year:
        failures.append(
            f"last observed DAIOE year {last_year} is older than the deployed "
            f"{deployed_last_year}"
        )
    return failures


def check_lost_employment(df: pl.DataFrame, previous: pl.DataFrame) -> list[str]:
    """Check that no deployed employment figure or total has become missing."""
    failures = []
    for column in ("emp_count", "emp_total"):
        # The first datasets had no totals.
        if column not in previous.columns:
            continue
        lost = (
            previous.filter(pl.col(column).is_not_null())
            .join(df.filter(pl.col(column).is_null()), on=KEY, how="semi")
            .sort("code_1", "sex", DATE)
        )
        if lost.is_empty():
            continue
        examples = "; ".join(" ".join(row) for row in lost.head(EXAMPLES)[KEY].rows())
        failures.append(
            f"lost employment: {lost.height} rows have no {column} but do in the "
            f"deployed data ({examples}). {HOW_TO_ACCEPT}"
        )
    return failures


def check_revisions(df: pl.DataFrame, previous: pl.DataFrame) -> list[str]:
    """
    Check that employment in the deployed months has not changed a lot.

    Compares the total of men and women, over rows with a figure in both datasets,
    so a figure SCB no longer suppresses does not count as a revision.
    """
    employment = pl.col("emp_count")
    deployed, new = (
        data.filter(employment.is_not_null()).select(*KEY, employment)
        for data in (previous, df)
    )
    revised = (
        deployed.join(new, on=KEY, suffix="_new")
        .group_by("month", "code_1")
        .agg(pl.col("emp_count", "emp_count_new").sum())
        .filter(employment > 0)
        .with_columns((pl.col("emp_count_new") / employment - 1).alias("change"))
        .filter(pl.col("change").abs() > MAX_REVISION)
        .sort(pl.col("change").abs(), DATE, "code_1", descending=[True, False, False])
    )
    if revised.is_empty():
        return []
    largest = "; ".join(
        f"{code} in {month}: {old:,.1f} to {revised_to:,.1f} ({change:+.0%})"
        for month, code, old, revised_to, change in revised.head(EXAMPLES).rows()
    )
    message = (
        f"employment changed by more than {MAX_REVISION:.0%} in {revised.height} "
        "occupation group-months already deployed, largest first (thousands): "
        f"{largest}. {HOW_TO_ACCEPT}"
    )
    return [message]


def check_against_previous(
    df: pl.DataFrame, previous: pl.DataFrame, *, accept_revisions: bool = False
) -> list[str]:
    """
    Check the new dataset against the deployed one.

    Parameters
    ----------
    df : pl.DataFrame
        New dataset.
    previous : pl.DataFrame
        Dataset deployed now.
    accept_revisions : bool
        Whether to allow large changes in employment already deployed, and
        figures that SCB no longer publishes.

    Returns
    -------
    list[str]
        One message per failed check.
    """
    failures = []

    lost = sorted(set(previous.columns) - set(df.columns))
    if lost:
        failures.append(f"columns missing versus the deployed data: {lost}")
    # check_structure reports these; the comparisons below need them.
    if not set(REQUIRED) <= set(df.columns):
        return failures
    gone = previous.join(df, on=KEY, how="anti")
    if gone.height:
        failures.append(f"{gone.height} deployed rows are missing")
    latest, deployed_latest = (
        data.select(DATE.max()).item() for data in (df, previous)
    )
    if latest < deployed_latest:
        failures.append(
            f"latest month {latest:%Y-%b} is older than the deployed "
            f"{deployed_latest:%Y-%b}"
        )
    failures += check_scores(df, previous)
    if not accept_revisions:
        failures += check_lost_employment(df, previous)
        failures += check_revisions(df, previous)
    return failures
