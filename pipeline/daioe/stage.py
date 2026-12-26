"""
DAIOE Processing Pipeline.

Reads monthly employment written by pipeline/scb, adds employment changes over 1,
3 and 6 months and the yearly DAIOE exposure scores, and writes the final parquet.
"""

from datetime import UTC, datetime

import polars as pl

from common import log
from daioe.config import DAIOE_SOURCE, OUTPUT_PATH, SCB_SOURCE
from daioe.employment import add_changes, prepare_employment
from daioe.exposure import extend_daioe_years, select_scores
from daioe.output import build_panel


def run_daioe() -> None:
    """Run the DAIOE processing pipeline end to end."""
    start = datetime.now(tz=UTC)
    log("=== DAIOE Processing Pipeline ===")

    employment = add_changes(prepare_employment(pl.scan_parquet(SCB_SOURCE)))
    scores = select_scores(pl.scan_parquet(DAIOE_SOURCE))
    panel = build_panel(employment, extend_daioe_years(scores, employment))

    panel.sink_parquet(OUTPUT_PATH, mkdir=True)
    log(f"Saved: {OUTPUT_PATH}")

    log(f"Pipeline complete in {datetime.now(tz=UTC) - start}")
