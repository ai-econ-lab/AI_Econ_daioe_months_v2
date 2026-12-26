"""Compare a new dataset with the deployed one."""

import polars as pl

from checks import DATE, REQUIRED


def check_against_previous(df: pl.DataFrame, previous: pl.DataFrame) -> list[str]:
    """
    Check the new dataset against the deployed one.

    Parameters
    ----------
    df : pl.DataFrame
        New dataset.
    previous : pl.DataFrame
        Dataset deployed now.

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
    if df.height < previous.height:
        failures.append(f"{df.height} rows, fewer than the deployed {previous.height}")
    latest, deployed_latest = (
        data.select(DATE.max()).item() for data in (df, previous)
    )
    if latest < deployed_latest:
        failures.append(
            f"latest month {latest:%Y-%b} is older than the deployed "
            f"{deployed_latest:%Y-%b}"
        )
    return failures
