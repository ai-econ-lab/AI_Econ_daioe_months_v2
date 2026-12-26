"""
SCB Employment Pipeline.

Downloads monthly employment by occupation and sex from Statistics Sweden (SCB)
and writes the parquet used by pipeline/daioe.
"""

from datetime import UTC, datetime

from common import log
from scb.config import OUTPUT_PATH, TABLE
from scb.pull import fetch_table


def run_scb() -> None:
    """Run the SCB employment pipeline end to end."""
    start = datetime.now(tz=UTC)
    log("=== SCB Employment Pipeline ===")

    table = fetch_table(TABLE)
    table.write_parquet(OUTPUT_PATH, mkdir=True)
    log(f"Saved: {OUTPUT_PATH} ({table.height:,} rows)")

    log(f"Pipeline complete in {datetime.now(tz=UTC) - start}")
