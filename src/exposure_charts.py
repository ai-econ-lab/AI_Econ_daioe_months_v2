"""Plotly figures of AI exposure: the sub-domain bars and the radar."""

from typing import TYPE_CHECKING

import plotly.graph_objects as go

from .charts import (
    BASE_LAYOUT,
    GRID_COLOR,
    bottom_legend,
    left_title,
    message_figure,
)
from .constants import AI_PCTL_COLS, METRICS

if TYPE_CHECKING:
    import polars as pl


def build_exposure_bar(df: pl.DataFrame, occupation: str, year: int) -> go.Figure:
    """
    Build a bar chart of an occupation's percentile rank per AI sub-domain.

    Parameters
    ----------
    df : pl.DataFrame
        Columns ``domain``, ``score``, ``level``, ``level_label`` and
        ``percentile``, from ``get_occ_core``.
    occupation : str
        Occupation name for the title.
    year : int
        Year for the title.

    Returns
    -------
    go.Figure
        The chart, or a message when there is no data.

    """
    if df.is_empty():
        return message_figure()

    fig = go.Figure(
        go.Bar(
            x=df["percentile"],
            y=df["domain"],
            orientation="h",
            marker={
                "color": df["percentile"],
                "colorscale": "Blues",
                "colorbar": {"title": "Percentile Rank"},
                "showscale": True,
                "cmin": 0,
                "cmax": 100,
            },
            customdata=df.select("level_label", "level", "score").rows(),
            hovertemplate=(
                "<b>%{y}</b><br>"
                "Percentile Rank: %{x:.0f}<br>"
                "Exposure Level: %{customdata[0]} (%{customdata[1]}/5)<br>"
                "Index Score: %{customdata[2]:.3f}<extra></extra>"
            ),
        ),
    )
    fig.update_layout(
        **BASE_LAYOUT,
        title=left_title(f"{occupation} Level of AI Exposure ({year})"),
        xaxis={"title": "Percentile Rank", "range": [0, 100]},
    )
    fig.update_xaxes(gridcolor=GRID_COLOR, zeroline=False)
    fig.update_yaxes(gridcolor=GRID_COLOR, zeroline=False)
    return fig


def build_exposure_radar(df: pl.DataFrame) -> go.Figure:
    """
    Build a radar chart of AI percentile ranks for several occupations.

    A sub-domain without any score that year gets no corner.

    Parameters
    ----------
    df : pl.DataFrame
        One row per occupation, with ``occupation`` and the percentile columns.

    Returns
    -------
    go.Figure
        The chart, or a message when there is nothing to draw.

    """
    corners = {
        column: label
        for column, label in zip(AI_PCTL_COLS, METRICS.values(), strict=True)
        if not df.is_empty() and df[column].is_not_null().any()
    }
    if not corners:
        return message_figure()

    fig = go.Figure()
    labels = list(corners.values())
    for row in df.iter_rows(named=True):
        ranks = [row[column] for column in corners]
        fig.add_trace(
            go.Scatterpolar(
                r=[*ranks, ranks[0]],
                theta=[*labels, labels[0]],
                fill="toself",
                name=row["occupation"],
                hovertemplate="%{theta}: %{r:.1f}%<extra></extra>",
            ),
        )
    fig.update_layout(
        **BASE_LAYOUT,
        polar={"radialaxis": {"visible": True, "range": [0, 100]}},
        showlegend=True,
        legend=bottom_legend(-0.25),
    )
    return fig
