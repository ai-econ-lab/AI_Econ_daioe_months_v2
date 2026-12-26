"""Pipeline constants: file location, SCB table and what to take from it."""

from pathlib import Path

from common import SCB_PARQUET

OUTPUT_PATH: Path = SCB_PARQUET

# Language and folder path of the table in SCB's database.
TableSpec = tuple[str, str, str, str, str]
TABLE: TableSpec = ("en", "AM", "AM0401", "AM0401I", "NAKUSysselYrke2012M")

# SCB counts each person in up to three overlapping categories: total employment,
# all employees and permanent employees. Adding them up counted everyone about
# 2.7 times, so only one is used.
DEGREE_OF_ATTACHMENT: str = "total employment"

# SCB's codes for "all occupations" and "occupations unidentifiable".
EXCLUDED_CODES: tuple[str, ...] = ("0000", "0002")
