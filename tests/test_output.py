"""Tests for the tables and the data export."""

import io

import pandas as pd
import polars as pl
import pytest

from src.constants import FIRST_COLS, METRICS
from src.data import lf
from src.export import export_data, strip_icon
from src.tables import as_great_table_html, readable_column_name


@pytest.mark.parametrize(
    ("column", "header"),
    [
        ("code_1", "SSYK Major Group"),
        ("chg_1m", "Emp Change 1mo ('000)"),
        ("pct_chg_6m", "Emp Change 6mo (%)"),
        ("daioe_genai_wavg", "Generative AI (Weighted Avg)"),
        ("pctl_daioe_genai_avg", "Generative AI Percentile (Average)"),
        ("daioe_genai_Level_Exposure", "Generative AI Exposure Level"),
        ("weight_sum", "Weight Sum"),
    ],
)
def test_readable_column_name(column: str, header: str) -> None:
    """Dataset columns get plain table headers."""
    assert readable_column_name(column) == header


def test_every_column_has_its_own_plain_name() -> None:
    """No header repeats or still shows the dataset's metric names."""
    # A metric that DAIOE adds later is not in METRICS yet and may not stop the run.
    known = "|".join(METRICS)
    columns = lf.select(pl.col(f"^(pctl_)?({known})_.*$"), pl.col(FIRST_COLS))
    columns = columns.collect_schema().names()
    headers = [readable_column_name(column) for column in columns]
    assert len(set(headers)) == len(columns)
    assert not [header for header in headers if "daioe " in header.lower()]


def test_strip_icon() -> None:
    """Leading emoji go, the text stays."""
    assert strip_icon("🖼️ Image Recognition") == "Image Recognition"
    assert strip_icon("Cooks") == "Cooks"


def test_table_html() -> None:
    """Numbers have two decimals and missing values are empty cells."""
    df = pl.DataFrame({"month": ["2024-Jan", "2024-Feb"], "emp_count": [1.234, None]})
    html = str(as_great_table_html(df))
    assert "Employment (&#x27;000)" in html
    assert ">1.23</td>" in html
    assert "None" not in html.split("<tbody")[1]
    assert "No data" in str(as_great_table_html(df.clear()))


@pytest.mark.parametrize(
    ("fmt", "read"),
    [
        ("csv", lambda content: pd.read_csv(io.StringIO(content))),
        ("parquet", lambda content: pd.read_parquet(io.BytesIO(content))),
        ("excel", lambda content: pd.read_excel(io.BytesIO(content))),
    ],
)
def test_export_can_be_read_back(fmt: str, read: callable) -> None:
    """Every download format holds the same rows, with missing values empty."""
    df = pd.DataFrame({"occupation": ["Cooks", "Kings"], "emp_count": [1.5, None]})
    pd.testing.assert_frame_equal(read(export_data(df, fmt)), df, check_dtype=False)
