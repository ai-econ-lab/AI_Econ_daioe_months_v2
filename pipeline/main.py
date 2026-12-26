"""
Data pipeline for the app's dataset.

Runs the SCB stage, which downloads monthly employment, and then the DAIOE stage,
which adds the AI exposure scores and writes the final parquet to data/.

Run
---
    uv run python main.py
"""

from daioe.stage import run_daioe
from scb.stage import run_scb


def main() -> None:
    """Run both stages in order."""
    run_scb()
    run_daioe()


if __name__ == "__main__":
    main()
