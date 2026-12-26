"""Great Tables rendering with readable column headers."""

from typing import TYPE_CHECKING

from shiny import ui

from .brand import BODY_FONT
from .constants import METRICS
from .export import strip_icon

if TYPE_CHECKING:
    import polars as pl

_COLUMN_NAMES: dict[str, str] = {
    "code_1": "SSYK Major Group",
    "emp_count": "Employment ('000)",
    "emp_total": "Employment, Men and Women ('000)",
    "daioe_carried_forward": "AI Scores Copied From Last DAIOE Year",
} | {
    f"{prefix}chg_{lag}m": f"Emp Change {lag}mo ({unit})"
    for prefix, unit in (("", "'000"), ("pct_", "%"))
    for lag in (1, 3, 6)
}

# Text placed after the metric's name, by column prefix and suffix. The
# percentile entry comes first because "_wavg" also matches it.
_METRIC_COLUMNS: list[tuple[str, str, str]] = [
    ("pctl_", "_wavg", "Percentile (Weighted Avg)"),
    ("pctl_", "_avg", "Percentile (Average)"),
    ("", "_wavg", "(Weighted Avg)"),
    ("", "_avg", "(Average)"),
    ("", "_Level_Exposure", "Exposure Level"),
]


def readable_column_name(column: str) -> str:
    """Turn a dataset column name into a table header."""
    if column in _COLUMN_NAMES:
        return _COLUMN_NAMES[column]
    for prefix, suffix, text in _METRIC_COLUMNS:
        metric = column.removeprefix(prefix).removesuffix(suffix)
        if column == f"{prefix}{metric}{suffix}" and metric in METRICS:
            return f"{strip_icon(METRICS[metric])} {text}"
    return column.replace("_", " ").title()


def as_great_table_html(df: pl.DataFrame) -> ui.TagChild:
    """Render a data frame as an HTML table; missing values are empty cells."""
    import polars.selectors as cs
    from great_tables import GT

    if df.is_empty():
        return ui.p("No data available for the selected filters.")

    table = (
        GT(df.rename(readable_column_name))
        .opt_row_striping()
        .tab_options(
            table_font_names=[name.strip(' "') for name in BODY_FONT.split(",")],
            table_width="100%",
        )
        .opt_stylize(style=2, color="blue")
        .fmt_number(columns=cs.float(), decimals=2)
        .sub_missing(missing_text="")
    )
    return ui.HTML(table.as_raw_html())
