"""Tests for the charts."""

import json
from datetime import date

import plotly.graph_objects as go
import polars as pl
import pytest

from src.charts import build_change_chart, build_count_chart
from src.constants import AI_PCTL_COLS
from src.exposure_charts import build_exposure_bar, build_exposure_radar


def _trend(*genders: str) -> pl.DataFrame:
    """Return two months per gender, the second one suppressed."""
    return pl.DataFrame(
        {
            "occupation": ["Cooks", "Cooks"],
            "month_date": [date(2024, 1, 1), date(2024, 2, 1)],
            "month": ["2024-Jan", "2024-Feb"],
            "emp_count": [150.0, None],
            "pct_chg_1m": [50.0, None],
        },
    ).join(pl.DataFrame({"gender": genders}), how="cross")


def _ranks(**scores: float | None) -> pl.DataFrame:
    """Return percentile ranks for occupations, the same in every sub-domain."""
    rows = [
        {"occupation": name} | dict.fromkeys(AI_PCTL_COLS, score)
        for name, score in scores.items()
    ]
    return pl.DataFrame(rows, schema_overrides=dict.fromkeys(AI_PCTL_COLS, pl.Float64))


def test_line_charts_show_their_own_column() -> None:
    """One chart draws the change, the other the count."""
    change = build_change_chart(_trend("All"), "Cooks")
    count = build_count_chart(_trend("All"), "Cooks")
    assert change.data[0].y[0] == 50
    assert count.data[0].y[0] == 150
    assert list(count.data[0].customdata) == ["50.0%", "N/A"]
    assert change.data[0].customdata[0] == 150


def test_suppressed_month_is_a_gap_in_the_count() -> None:
    """The count line has an empty point that is not bridged."""
    line = build_count_chart(_trend("All"), "Cooks").data[0]
    assert len(line.y) == 2
    assert line.y[1] != line.y[1]  # NaN
    assert not line.connectgaps


@pytest.mark.parametrize("build", [build_change_chart, build_count_chart])
def test_suppressed_month_can_be_sent_to_the_browser(build: callable) -> None:
    """Shiny drops the connection on a NaN, except in a flat number array."""
    state = go.FigureWidget(build(_trend("All"), "Cooks")).get_state()
    json.dumps(state, allow_nan=False, default=str)


@pytest.mark.parametrize("build", [build_change_chart, build_count_chart])
def test_lines_and_titles(build: callable) -> None:
    """Gender lines get a legend; a comparison has a line per occupation."""
    total = build(_trend("All"), "Cooks")
    assert not total.layout.showlegend
    assert "of Cooks in Sweden" in total.layout.title.text
    overlay = build(_trend("All", "Women"), "Cooks", smooth=True)
    assert [line.name for line in overlay.data] == ["All", "Women"]
    assert overlay.layout.showlegend
    assert "3-Month Moving Average" in overlay.layout.title.text
    comparison = build(_trend("All"))
    assert [line.name for line in comparison.data] == ["Cooks"]
    assert "by Occupation in Sweden" in comparison.layout.title.text


def test_empty_data_gives_a_message() -> None:
    """Every chart explains that there is nothing to draw, without axes."""
    empty = pl.DataFrame()
    for figure in (
        build_change_chart(empty, "Cooks"),
        build_count_chart(empty),
        build_exposure_bar(empty, "Cooks", 2024),
        build_exposure_radar(empty),
        build_exposure_radar(_ranks(Cooks=None)),
    ):
        assert not figure.data
        assert figure.layout.annotations[0].text == "No data available"
        assert figure.layout.xaxis.visible is False


def test_exposure_bar_draws_the_percentile() -> None:
    """Bars show the rank; the hover text has the level and score."""
    exposure = pl.DataFrame(
        {
            "domain": ["Translation"],
            "score": [0.7],
            "level": [3],
            "level_label": ["Medium"],
            "percentile": [40.0],
        },
    )
    bar = build_exposure_bar(exposure, "Cooks", 2024).data[0]
    assert list(bar.x) == [40]
    assert list(bar.customdata[0]) == ["Medium", 3, 0.7]


def test_radar_draws_closed_shapes() -> None:
    """Each occupation returns to its first corner."""
    figure = build_exposure_radar(_ranks(Cooks=40.0, Kings=80.0))
    assert [trace.name for trace in figure.data] == ["Cooks", "Kings"]
    assert list(figure.data[1].r) == [80] * (len(AI_PCTL_COLS) + 1)
    assert figure.data[0].theta[0] == figure.data[0].theta[-1]


def test_radar_leaves_out_a_sub_domain_without_scores() -> None:
    """A missing sub-domain has no corner, also when it would be the first."""
    ranks = _ranks(Cooks=40.0).with_columns(
        pl.lit(None, dtype=pl.Float64).alias(AI_PCTL_COLS[0]),
    )
    trace = build_exposure_radar(ranks).data[0]
    assert list(trace.r) == [40] * len(AI_PCTL_COLS)
    assert not any("Generative AI" in corner for corner in trace.theta)
