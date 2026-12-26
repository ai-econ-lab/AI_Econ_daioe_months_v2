"""Tests for scb.pull, using a stand-in for the SCB API."""

from typing import Any

import pytest

from scb import pull
from scb.config import TableSpec
from scb.pull import fetch_table, find_key

SPEC: TableSpec = ("en", "AM", "AM0401", "AM0401I", "TABLE")


class FakeSCB:
    """Mimic pyscbwrapper's SCB class for one small table."""

    attachments: tuple[str, ...] = ("employees, total", "total employment")

    def __init__(self, *spec: str) -> None:
        """Accept a table specification, like the real class."""
        self.query: dict[str, Any] = {}

    def get_variables(self) -> dict[str, list[str]]:
        """Return the labels of each variable."""
        return {
            "degree of attachment to the labour market": list(self.attachments),
            "occupation": ["All", "unidentifiable", "Managers"],
            "sex": ["men", "women", "total"],
            "observations": ["Employed persons", "Margin of error"],
            "month": ["2015M01", "2015M04"],
        }

    def set_query(self, **query: Any) -> None:
        """Store the query so tests can inspect it."""
        self.query = query

    def get_query(self) -> dict[str, list[dict[str, Any]]]:
        """Return the codes selected for each variable, in query order."""
        selections = {
            "Anknytningsgrad": ["SYSTOT"],
            "Yrke": ["0000", "0002", "1"],
            "Tid": ["2015M01", "2015M04"],
            "ContentsCode": ["000000QN"],
            "Kon": ["1", "2", "1+2"],
        }
        return {
            "query": [
                {"code": code, "selection": {"values": values}}
                for code, values in selections.items()
            ],
        }

    def get_data(self) -> dict[str, list[dict[str, list[str]]]]:
        """Return employment in an order that is not the output's."""
        return {
            "data": [
                {"key": ["SYSTOT", "1", "1+2", "2015M01"], "values": ["7.0"]},
                {"key": ["SYSTOT", "1", "2", "2015M01"], "values": [".."]},
                {"key": ["SYSTOT", "1", "1", "2015M04"], "values": ["6.5"]},
                {"key": ["SYSTOT", "1", "1", "2015M01"], "values": ["5.0"]},
                {"key": ["SYSTOT", "0000", "1", "2015M01"], "values": ["99.0"]},
                {"key": ["SYSTOT", "0002", "1", "2015M01"], "values": ["9.0"]},
            ],
        }


def test_find_key_ignores_case_and_reports_missing_variables() -> None:
    """Variables are found by part of their name; a missing one is an error."""
    variables = {"Occupation (SSYK 2012)": [], "sex": []}

    assert find_key(variables, "occupation") == "Occupation (SSYK 2012)"
    with pytest.raises(KeyError, match="month"):
        find_key(variables, "month")


def test_fetch_table_labels_codes_and_sorts_by_date(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """All occupations and the unidentified go; January comes before April."""
    monkeypatch.setattr(pull, "SCB", FakeSCB)

    out = fetch_table(SPEC)

    assert out.columns == ["code_1", "sex", "month", "value", "occupation"]
    assert out.rows() == [
        ("1", "men", "2015-Jan", "5.0", "Managers"),
        ("1", "men", "2015-Apr", "6.5", "Managers"),
        ("1", "total", "2015-Jan", "7.0", "Managers"),
        ("1", "women", "2015-Jan", "..", "Managers"),
    ]


def test_fetch_table_asks_for_one_degree_of_attachment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only total employment is requested, for men, women and both together."""
    created: list[FakeSCB] = []

    def create(*spec: str) -> FakeSCB:
        """Keep each fake API object for inspection."""
        created.append(FakeSCB(*spec))
        return created[-1]

    monkeypatch.setattr(pull, "SCB", create)
    fetch_table(SPEC)

    assert created[0].query == {
        "degreeofattachmenttothelabourmarket": ["total employment"],
        "occupation": ["All", "unidentifiable", "Managers"],
        "month": ["2015M01", "2015M04"],
        "observations": "Employed persons",
        "sex": ["men", "women", "total"],
    }


def test_fetch_table_stops_without_total_employment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """If SCB renames the category, no other one is used in its place."""
    monkeypatch.setattr(FakeSCB, "attachments", ("employees, total",))
    monkeypatch.setattr(pull, "SCB", FakeSCB)

    with pytest.raises(ValueError, match="total employment"):
        fetch_table(SPEC)
