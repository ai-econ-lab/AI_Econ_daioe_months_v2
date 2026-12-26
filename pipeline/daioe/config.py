"""Pipeline constants: data sources, SSYK level and lengths of the changes."""

from pathlib import Path

from common import DATA_DIR, SCB_PARQUET

# The yearly app's published dataset. It already has the scores averaged to each
# SSYK level, so this pipeline does not repeat that work.
DAIOE_SOURCE: str = (
    "https://raw.githubusercontent.com/ai-econ-lab/AI_Econ_daioe_years_v2/"
    "main/data/daioe_scb_years_processed.parquet"
)
SCB_SOURCE: Path = SCB_PARQUET
# Not the app's copy in the root data/: the workflow checks the file before copying it.
OUTPUT_PATH: Path = DATA_DIR / "scb_months_lvl1.parquet"

# SCB publishes monthly employment for 1-digit occupations only.
SSYK_LEVEL: str = "SSYK1"

# SCB's label for men and women together.
BOTH_SEXES: str = "total"

# Months between the two figures of each employment change.
CHANGE_MONTHS: tuple[int, ...] = (1, 3, 6)
