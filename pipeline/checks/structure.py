"""Check that a dataset has the expected columns, groups and months."""

import polars as pl

from checks import CARRIED_FORWARD, DATE, KEY, REQUIRED

# Repeats values from the stages' config files on purpose, so this check does not
# share their mistakes.
EXPECTED_CODES = {str(i) for i in range(1, 10)}
EXPECTED_SEXES = {"men", "women"}
FIRST_MONTH = "2015-Jan"


def check_structure(df: pl.DataFrame) -> list[str]:
    """Check columns, keys, groups and months."""
    missing = [column for column in REQUIRED if column not in df.columns]
    if missing:
        return [f"missing required columns: {missing}"]
    return check_groups(df) + check_months(df) + check_carried_forward(df)


def check_groups(df: pl.DataFrame) -> list[str]:
    """Check for duplicate rows and for missing or unknown groups."""
    failures = []

    duplicates = df.height - df.select(KEY).unique().height
    if duplicates:
        failures.append(f"{duplicates} duplicate rows on key {KEY}")

    for name, column, expected in (
        ("occupation codes", "code_1", EXPECTED_CODES),
        ("sexes", "sex", EXPECTED_SEXES),
    ):
        found = set(df[column].unique())
        if found != expected:
            failures.append(f"{name} are {sorted(found)}, expected {sorted(expected)}")
    return failures


def check_months(df: pl.DataFrame) -> list[str]:
    """Check that no month is missing or incomplete."""
    failures = []

    months = df.select(DATE.unique().sort()).to_series()
    first, last = months[0], months[-1]
    if not months.equals(pl.date_range(first, last, "1mo", eager=True)):
        failures.append("months are not contiguous")
    if f"{first:%Y-%b}" != FIRST_MONTH:
        failures.append(f"first month is {first:%Y-%b}, expected {FIRST_MONTH}")
    if df.group_by("month").len()["len"].n_unique() > 1:
        failures.append("months do not all have the same number of rows")
    return failures


def check_carried_forward(df: pl.DataFrame) -> list[str]:
    """Check that every row says whether its scores are copies."""
    carried = df[CARRIED_FORWARD]
    if carried.dtype != pl.Boolean:
        return [f"{CARRIED_FORWARD} is {carried.dtype}, expected Boolean"]
    if carried.null_count():
        return [f"{CARRIED_FORWARD}: {carried.null_count()} null values"]
    return []
