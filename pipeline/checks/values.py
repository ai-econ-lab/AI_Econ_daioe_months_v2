"""Check that the values in a dataset are possible and agree with each other."""

import polars as pl
import polars.selectors as cs

from checks import GUARD_METRIC

# Plausibility bounds for the national total (thousands of employed persons,
# summed over the nine occupation groups and both sexes). Swedish employment at
# ages 15-74 is roughly 4.4 to 5.5 million; adding up SCB's three overlapping
# categories gave about 14 million.
TOTAL_EMPLOYMENT_BOUNDS = (3_000, 8_000)


def check_values(df: pl.DataFrame) -> list[str]:
    """Check value ranges, employment and missing scores."""
    return check_ranges(df) + check_employment(df) + check_missing_scores(df)


def check_ranges(df: pl.DataFrame) -> list[str]:
    """Check for NaN/inf, and for percentiles and levels outside their range."""
    failures = []

    for column in df.select(cs.float()):
        bad = (column.is_nan() | column.is_infinite()).sum()
        if bad:
            failures.append(f"{column.name}: {bad} NaN/inf values")

    for columns, low, high in (
        (cs.starts_with("pctl_"), 0, 100),
        (cs.ends_with("_Level_Exposure"), 1, 5),
    ):
        for column in df.select(columns):
            lo, hi = column.min(), column.max()
            if lo is not None and not (low <= lo and hi <= high):
                failures.append(
                    f"{column.name}: outside {low}-{high} (min {lo}, max {hi})"
                )
    return failures


def check_employment(df: pl.DataFrame) -> list[str]:
    """Check for negative employment and an implausible national total."""
    failures = []

    if (df["emp_count"] < 0).any():
        failures.append("emp_count has negative values")

    low, high = TOTAL_EMPLOYMENT_BOUNDS
    totals = df.group_by("month").agg(pl.col("emp_count").sum())["emp_count"]
    outside = totals.filter((totals < low) | (totals > high))
    if len(outside):
        failures.append(
            f"{len(outside)} months have total employment outside {low:,}-{high:,} "
            f"thousand (range {outside.min():,.0f}-{outside.max():,.0f})"
        )
    return failures


def check_missing_scores(df: pl.DataFrame) -> list[str]:
    """Check that percentiles and levels are missing exactly when scores are."""
    failures = []

    # A percentile on a null score is how unscored occupations got ranked as
    # most exposed.
    for wavg in df.select(cs.ends_with("_wavg") & cs.starts_with("daioe_")).columns:
        level = wavg.removesuffix("_wavg") + "_Level_Exposure"
        for derived in (f"pctl_{wavg}", level):
            if derived not in df.columns:
                continue
            mismatch = (df[wavg].is_null() != df[derived].is_null()).sum()
            if mismatch:
                failures.append(
                    f"{derived}: null pattern differs from {wavg} in {mismatch} rows"
                )

    unscored = df[GUARD_METRIC].null_count()
    if unscored:
        failures.append(f"{GUARD_METRIC}: {unscored} rows have no score")
    return failures
