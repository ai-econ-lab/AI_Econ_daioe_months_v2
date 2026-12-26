"""Checks a new dataset has to pass, and what they share."""

import polars as pl

KEY = ["code_1", "sex", "month"]
# The military is excluded, so every occupation group has a DAIOE score. A missing
# one means unscored occupations are propagating again.
GUARD_METRIC = "daioe_allapps_wavg"
CARRIED_FORWARD = "daioe_carried_forward"
# Months between the two figures of each employment change.
CHANGE_MONTHS = (1, 3, 6)
CHANGES = [f"{prefix}_{m}m" for prefix in ("chg", "pct_chg") for m in CHANGE_MONTHS]
REQUIRED = [
    *KEY,
    "occupation",
    "year",
    "emp_count",
    "emp_total",
    *CHANGES,
    GUARD_METRIC,
    CARRIED_FORWARD,
]
# Failures that can affect many rows or columns name only the first few.
EXAMPLES = 5
# The month as a date, because names such as 2015-Apr sort wrongly.
DATE = pl.col("month").str.to_date("%Y-%b")
