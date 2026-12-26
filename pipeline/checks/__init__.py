"""Checks a new dataset has to pass, and what they share."""

import polars as pl

KEY = ["code_1", "sex", "month"]
# The military is excluded, so every occupation group has a DAIOE score. A missing
# one means unscored occupations are propagating again.
GUARD_METRIC = "daioe_allapps_wavg"
REQUIRED = [*KEY, "occupation", "year", "emp_count", GUARD_METRIC]
# The month as a date, because names such as 2015-Apr sort wrongly.
DATE = pl.col("month").str.to_date("%Y-%b")
