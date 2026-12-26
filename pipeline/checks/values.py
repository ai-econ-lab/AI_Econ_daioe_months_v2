"""Check that the values in a dataset are possible and agree with each other."""

import polars as pl
import polars.selectors as cs

from checks import CHANGE_MONTHS, DATE, EXAMPLES, GUARD_METRIC

# Plausibility bounds for the national total (thousands of employed persons,
# summed over the nine occupation groups and both sexes). Swedish employment at
# ages 15-74 is roughly 4.4 to 5.5 million; adding up SCB's three overlapping
# categories gave about 14 million.
TOTAL_EMPLOYMENT_BOUNDS = (3_000, 8_000)
# Allowed difference between a change and the one computed here, for float noise.
TOLERANCE = 1e-6
# SCB rounds men, women and their total separately, to one decimal, so the total
# can differ by 0.1 from the sum.
ROUNDING = 0.15


def check_values(df: pl.DataFrame) -> list[str]:
    """Check value ranges, employment, its totals and changes, and missing scores."""
    return (
        check_ranges(df)
        + check_employment(df)
        + check_totals(df)
        + check_changes(df)
        + check_missing_scores(df)
    )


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


def check_totals(df: pl.DataFrame) -> list[str]:
    """
    Check SCB's totals against the figures for men and women.

    When SCB publishes only one of the two, the total has to be at least that.
    """
    total, known = pl.col("emp_total"), pl.col("known")
    complete = pl.col("figures") == pl.col("rows")
    wrong = (
        df.group_by("code_1", "month")
        .agg(
            pl.len().alias("rows"),
            pl.col("emp_count").count().alias("figures"),
            pl.col("emp_count").sum().alias("known"),
            total.n_unique().alias("totals"),
            total.first(),
        )
        .filter(
            (pl.col("totals") > 1)
            | (complete & total.is_null())
            | (total < known - ROUNDING)
            | (complete & (total > known + ROUNDING))
        )
        .sort("code_1", DATE)
    )
    if wrong.is_empty():
        return []
    examples = "; ".join(
        f"{code} in {month}: total {found}, men and women {expected:.1f}"
        for code, month, found, expected in wrong.head(EXAMPLES)
        .select("code_1", "month", total, known)
        .rows()
    )
    count = f"{wrong.height} occupation group-months"
    return [f"emp_total: {count} do not match emp_count ({examples})"]


def check_changes(df: pl.DataFrame) -> list[str]:
    """
    Check every employment change against the two months it compares.

    A change must be null exactly when one of the months has no employment, and a
    percent change also when the earlier month has zero. The earlier month is
    looked up by date, so a gap in the months cannot shift the comparison.
    """
    failures = []

    group = ["code_1", "sex", "date"]
    dated = df.with_columns(DATE.alias("date"))
    count, prior = pl.col("emp_count"), pl.col("prior")
    for months in CHANGE_MONTHS:
        earlier = dated.select(
            "code_1",
            "sex",
            pl.col("date").dt.offset_by(f"{months}mo"),
            count.alias("prior"),
        )
        compared = dated.join(earlier, on=group, how="left").sort(group)
        for column, expected in (
            (f"chg_{months}m", count - prior),
            (f"pct_chg_{months}m", (count / prior.replace(0, None) - 1) * 100),
        ):
            found = pl.col(column)
            wrong = compared.with_columns(expected.alias("expected")).filter(
                (found.is_null() != pl.col("expected").is_null())
                | ((found - pl.col("expected")).abs() > TOLERANCE)
            )
            if wrong.is_empty():
                continue
            examples = "; ".join(
                f"{code} {sex} {month}: {value}, expected {right}"
                for code, sex, month, value, right in wrong.head(EXAMPLES)
                .select(
                    "code_1", "sex", "month", cs.by_name(column, "expected").round(4)
                )
                .rows()
            )
            failures.append(
                f"{column}: {wrong.height} rows do not match emp_count and its value "
                f"{months} months earlier ({examples})"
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
