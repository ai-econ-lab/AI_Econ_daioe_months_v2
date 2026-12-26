"""Tests for scb.stage, using a stand-in for the SCB download."""

from pathlib import Path

import polars as pl
import pytest
from test_pull import FakeSCB

from scb import pull, stage


@pytest.fixture
def output_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Let the stage use the fake API and write to a temporary folder."""
    path = tmp_path / "data" / "out.parquet"
    monkeypatch.setattr(pull, "SCB", FakeSCB)
    monkeypatch.setattr(stage, "OUTPUT_PATH", path)
    return path


def test_stage_writes_the_table(output_path: Path) -> None:
    """The table is saved, and the data folder is created if needed."""
    stage.run_scb()

    values = pl.read_parquet(output_path)["value"].to_list()
    assert values == ["5.0", "6.5", "7.0", ".."]


def test_stage_stops_without_data(
    output_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An empty reply is an error, and nothing is written."""
    monkeypatch.setattr(FakeSCB, "get_data", lambda self: {"data": []})

    with pytest.raises(pl.exceptions.NoDataError):
        stage.run_scb()

    assert not output_path.exists()
