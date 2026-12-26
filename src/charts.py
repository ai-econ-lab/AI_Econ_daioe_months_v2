"""The style shared by the Plotly figures, and the employment line charts."""

import plotly.express as px
import plotly.graph_objects as go
import polars as pl

from .brand import BODY_FONT, HEADING_COLOR, HEADING_FONT, TEXT_COLOR

TRANSPARENT = "rgba(0,0,0,0)"
GRID_COLOR = "#E5E5E5"
BASE_LAYOUT: dict = {
    "paper_bgcolor": TRANSPARENT,
    "plot_bgcolor": TRANSPARENT,
    "font": {"family": BODY_FONT, "color": TEXT_COLOR, "size": 13},
    "title_font": {"family": HEADING_FONT, "color": HEADING_COLOR, "size": 15},
    "hoverlabel": {"font": {"family": BODY_FONT, "size": 12}},
    "margin": {"l": 20, "r": 20, "t": 45, "b": 20},
}


def left_title(text: str) -> dict[str, str | float]:
    """Return the settings for a left-aligned chart title."""
    return {"text": text, "x": 0.01, "xanchor": "left"}


def bottom_legend(y: float) -> dict[str, str | float | None]:
    """Return the settings for a horizontal legend below the chart."""
    return {
        "orientation": "h",
        "yanchor": "bottom",
        "y": y,
        "xanchor": "center",
        "x": 0.5,
        "title": None,
    }


def message_figure(text: str = "No data available") -> go.Figure:
    """Return a blank figure with a centered message."""
    fig = go.Figure()
    fig.add_annotation(
        text=text,
        showarrow=False,
        font={"size": 16, "color": "#999"},
        xref="paper",
        yref="paper",
        x=0.5,
        y=0.5,
    )
    fig.update_layout(
        **BASE_LAYOUT,
        xaxis={"visible": False},
        yaxis={"visible": False},
    )
    return fig


def _line_chart(
    df: pl.DataFrame,
    y: str,
    y_label: str,
    occupation: str | None,
    title: str,
    hover: str,
    hover_column: str,
    *,
    smooth: bool,
) -> go.Figure:
    """
    Build a monthly line chart for one occupation or a comparison.

    One occupation gets a line per gender, and a legend only if there are more
    lines than the total. ``hover`` can use the values of ``hover_column`` as
    ``customdata``.
    """
    color = "gender" if occupation else "occupation"
    if occupation and df["gender"].n_unique() == 1:
        color = None
    fig = px.line(
        df.with_columns(
            pl.format("{}%", pl.col("pct_chg_1m").round(1))
            .fill_null("N/A")
            .alias("pct_label"),
        ),
        x="month_date",
        y=y,
        color=color,
        markers=True,
        custom_data=[hover_column],
        labels={"month_date": "Month", y: y_label},
    )
    # Shiny can send missing numbers in a flat array only.
    fig.for_each_trace(lambda line: line.update(customdata=line.customdata.ravel()))
    name = "" if occupation else "<b>%{fullData.name}</b><br>"
    fig.update_traces(
        line={"width": 3},
        marker={"size": 8},
        hovertemplate=f"{name}Month: %{{x|%Y-%b}}<br>{hover}<extra></extra>",
    )
    subject = f"of {occupation}" if occupation else "by Occupation"
    suffix = " (3-Month Moving Average)" if smooth else ""
    fig.update_layout(
        **BASE_LAYOUT,
        title=left_title(f"{title} {subject} in Sweden{suffix}"),
        legend=bottom_legend(-0.35),
        showlegend=color is not None,
    )
    fig.update_xaxes(
        gridcolor=GRID_COLOR,
        zeroline=False,
        tickangle=-45,
        tickformat="%b %Y",
        dtick="M3",
    )
    fig.update_yaxes(gridcolor=GRID_COLOR, zeroline=False)
    return fig


def build_change_chart(
    df: pl.DataFrame,
    occupation: str | None = None,
    *,
    smooth: bool = False,
) -> go.Figure:
    """
    Build a line chart of the 1-month percentage change in employment.

    Parameters
    ----------
    df : pl.DataFrame
        Result of ``get_occ_employment`` or ``get_comparison_employment``.
    occupation : str | None
        Name of the only occupation, or None to compare occupations.
    smooth : bool
        Whether the values are a 3-month moving average, for the title.

    Returns
    -------
    go.Figure
        The chart, or a message when there is no data.

    """
    if df.is_empty():
        return message_figure()
    fig = _line_chart(
        df,
        y="pct_chg_1m",
        y_label="Employment change (%)" if occupation else "Employment Change (%)",
        occupation=occupation,
        title="Monthly Employment Change",
        hover="Change: %{y:.1f}%<br>Employment: %{customdata:,.0f}",
        hover_column="emp_count",
        smooth=smooth,
    )
    fig.update_traces(connectgaps=True)
    fig.add_hline(y=0, line_color="grey", line_width=1)
    fig.update_layout(yaxis_ticksuffix="%")
    return fig


def build_count_chart(
    df: pl.DataFrame,
    occupation: str | None = None,
    *,
    smooth: bool = False,
) -> go.Figure:
    """
    Build a line chart of monthly employment; see ``build_change_chart``.

    Months that SCB suppresses are gaps in the line, unless ``smooth`` is used:
    the average then covers the other months.
    """
    if df.is_empty():
        return message_figure()
    return _line_chart(
        df,
        y="emp_count",
        y_label="Employment" if occupation else "Employment ('000)",
        occupation=occupation,
        title="Monthly Employment",
        hover="Employment: %{y:,.0f}<br>1-mo Change: %{customdata}",
        hover_column="pct_label",
        smooth=smooth,
    )
