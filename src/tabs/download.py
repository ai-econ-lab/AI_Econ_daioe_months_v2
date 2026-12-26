"""Download Data tab: filter the full dataset and export it."""

from collections.abc import Iterator

import polars as pl
from shiny import Inputs, reactive, render
from shiny.express import expressify, ui

from ..components import hint
from ..constants import FIRST_COLS
from ..data import GENDER_CHOICES, OCCUPATIONS, YEAR_MAX, YEAR_MIN, full_lf
from ..export import FORMATS, export_data
from ..tables import as_great_table_html


@expressify(has_docstring=True)
def _filters() -> None:
    """Show the download filters."""
    ui.input_slider(
        "dl_year_range",
        "Year Range",
        min=YEAR_MIN,
        max=YEAR_MAX,
        value=[YEAR_MIN, YEAR_MAX],
        sep="",
    )
    ui.input_selectize(
        "dl_occupations",
        "Occupations",
        choices=OCCUPATIONS,
        multiple=True,
        options={"placeholder": "Leave empty to include all..."},
    )
    hint("Leave empty to include all occupations.")
    ui.input_select(
        "dl_gender",
        "Gender",
        choices={"All": "All"} | GENDER_CHOICES,
        selected="All",
    )
    ui.input_select(
        "dl_format",
        "Format",
        choices={"csv": "CSV", "parquet": "Parquet", "excel": "Excel"},
        selected="csv",
    )


@expressify(has_docstring=True)
def download_tab(app_input: Inputs) -> None:
    """Show the Download Data tab."""

    @reactive.calc
    def selection() -> pl.DataFrame:
        """Apply the filters; no occupations means all of them."""
        rows = full_lf.filter(pl.col("year").is_between(*app_input.dl_year_range()))
        if occupations := app_input.dl_occupations():
            rows = rows.filter(pl.col("occupation").is_in(occupations))
        if (gender := app_input.dl_gender()) != "All":
            rows = rows.filter(pl.col("gender") == gender)
        return rows.collect()

    with ui.nav_panel("Download Data"), ui.layout_sidebar():
        with ui.sidebar(title="Download Filters", width=280):
            _filters()

            @render.download(
                filename=lambda: f"daioe_months.{FORMATS[app_input.dl_format()][0]}",
                media_type=lambda: FORMATS[app_input.dl_format()][1],
            )
            def download_data() -> Iterator[str | bytes]:
                """Export the filtered rows in the chosen format."""
                yield export_data(selection().to_pandas(), app_input.dl_format())

        ui.p(
            "Export row-level monthly occupation data including employment counts, "
            "percentage changes, and AI exposure scores. Use the sidebar to filter "
            "by year and occupation.",
            class_="text-muted mb-3",
        )

        with ui.layout_columns(col_widths=[6, 6]):
            with ui.value_box(theme="primary"):
                "Rows"

                @render.text
                def dl_row_count() -> str:
                    """Show the number of rows."""
                    return f"{selection().height:,}"

            with ui.value_box(theme="primary"):
                "Columns"

                @render.text
                def dl_col_count() -> str:
                    """Show the number of columns."""
                    return f"{selection().width:,}"

        with ui.card(full_screen=True):
            ui.card_header("Data Preview (first 50 rows)")

            @render.ui
            def dl_preview() -> ui.TagChild:
                """Show the first rows, with the main columns first."""
                rows = selection().head(50)
                return as_great_table_html(
                    rows.select(*FIRST_COLS, pl.exclude(FIRST_COLS)),
                )
