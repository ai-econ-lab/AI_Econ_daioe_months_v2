"""Export charts as PNG and data as CSV, Parquet or Excel."""

import copy
import io
import re
from functools import cache
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pandas as pd
    import plotly.graph_objects as go

# File extension and browser media type for each download format.
FORMATS: dict[str, tuple[str, str]] = {
    "csv": ("csv", "text/csv; charset=utf-8"),
    "parquet": ("parquet", "application/octet-stream"),
    "excel": (
        "xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ),
}


def strip_icon(label: str) -> str:
    """Remove a leading emoji and the space after it."""
    return re.sub(r"^[^\x00-\x7F]+\s*", "", label)


@cache
def _start_kaleido() -> None:
    """Start the image export server once per process."""
    import kaleido

    kaleido.start_sync_server(silence_warnings=True)


def export_fig(fig: go.Figure, width: int = 1000, height: int = 650) -> bytes:
    """Return a figure as PNG, on white and without emoji in the axis labels."""
    _start_kaleido()
    fig = copy.deepcopy(fig)
    for trace in fig.data:
        if trace.type == "bar":
            trace.y = [strip_icon(label) for label in trace.y]
        elif trace.type == "scatterpolar":
            trace.theta = [strip_icon(label) for label in trace.theta]
            fig.update_layout(polar_bgcolor="white")
    fig.update_layout(paper_bgcolor="white", plot_bgcolor="white")
    return fig.to_image(format="png", scale=2, width=width, height=height)


def export_data(df: pd.DataFrame, fmt: str) -> str | bytes:
    """Return a data frame as csv, parquet or excel file contents."""
    if fmt == "parquet":
        return df.to_parquet(index=False)
    if fmt == "excel":
        buffer = io.BytesIO()
        df.to_excel(buffer, index=False, engine="openpyxl")
        return buffer.getvalue()
    return df.to_csv(index=False)
