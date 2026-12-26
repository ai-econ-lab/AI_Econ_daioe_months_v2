"""
validate.py.
------------
Gate for the monthly dataset the app deploys and publishes. The pipeline workflow
runs it before the new dataset replaces the one in the root data/. Exits non-zero
listing every failed check.

Usage, from pipeline/:
    uv run python validate.py ../data/scb_months_lvl1.parquet
    uv run python validate.py NEW.parquet --previous DEPLOYED.parquet

Add --accept-revisions to allow large changes in employment already deployed, and
figures that SCB no longer publishes.
"""

import argparse
import sys
from pathlib import Path

import polars as pl

from checks.previous import check_against_previous
from checks.structure import check_structure
from checks.values import check_values


def main() -> None:
    """Validate a dataset and exit non-zero if any check fails."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("path", type=Path, help="parquet file to validate")
    parser.add_argument("--previous", type=Path, help="currently deployed parquet")
    parser.add_argument(
        "--accept-revisions",
        action="store_true",
        help="allow large changes and missing figures in employment already deployed",
    )
    args = parser.parse_args()

    df = pl.read_parquet(args.path)
    failures = check_structure(df)
    if not failures:
        failures = check_values(df)
    if args.previous is not None:
        failures += check_against_previous(
            df,
            pl.read_parquet(args.previous),
            accept_revisions=args.accept_revisions,
        )

    if failures:
        print(f"FAILED: {len(failures)} check(s) on {args.path}")
        for failure in failures:
            print(f"  - {failure}")
        sys.exit(1)
    print(f"OK: {args.path} passed all checks ({df.height} rows)")


if __name__ == "__main__":
    main()
