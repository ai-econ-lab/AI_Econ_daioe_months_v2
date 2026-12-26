"""Compare Occupations tab: up to five occupations side by side."""

import polars as pl
from shiny import Inputs, reactive, render
from shiny.express import expressify, ui

from ..calcs import get_comp_year_data, get_comparison_employment
from ..charts import build_change_chart, build_count_chart
from ..components import chart_card, hint
from ..data import (
    GENDER_CHOICES,
    OCCUPATIONS,
    RECENT_YEARS,
    YEAR_MAX,
    YEAR_MIN,
    YEARS,
    lf,
)
from ..exposure_charts import build_exposure_radar
from ..tables import as_great_table_html


@expressify(has_docstring=True)
def _sidebar() -> None:
    """Show the tab's inputs."""
    ui.input_selectize(
        "comp_occupations",
        "Occupations",
        choices=OCCUPATIONS,
        multiple=True,
        options={"maxItems": 5, "placeholder": "Search occupation..."},
        selected=OCCUPATIONS[:2],
    )
    hint("Select up to five occupations to compare.")
    ui.input_select(
        "comp_gender",
        "Gender",
        choices={"All": "All"} | GENDER_CHOICES,
        selected="All",
    )
    ui.input_select(
        "comp_year",
        "Year",
        choices=[str(year) for year in YEARS],
        selected=str(YEAR_MAX),
    )
    ui.hr()
    ui.p("Trend filters:", class_="fw-semibold mb-1 small")
    ui.input_slider(
        "comp_year_range",
        "Employment date range",
        min=YEAR_MIN,
        max=YEAR_MAX,
        value=RECENT_YEARS,
        sep="",
    )
    ui.input_checkbox("comp_smooth", "Apply 3-month moving average", value=False)


@expressify(has_docstring=True)
def compare_tab(app_input: Inputs) -> None:
    """Show the Compare Occupations tab."""

    @reactive.calc
    def year_data() -> tuple[pl.DataFrame, pl.DataFrame]:
        """Get the summary and AI exposure of the selected occupations."""
        return get_comp_year_data(
            lf,
            list(app_input.comp_occupations()),
            int(app_input.comp_year()),
            app_input.comp_gender(),
        )

    @reactive.calc
    def trend() -> pl.DataFrame:
        """Get monthly employment of the selected occupations."""
        return get_comparison_employment(
            lf,
            list(app_input.comp_occupations()),
            app_input.comp_gender(),
            app_input.comp_year_range(),
            smooth=app_input.comp_smooth(),
        )

    with ui.nav_panel("Compare Occupations"), ui.layout_sidebar():
        with ui.sidebar(title="Compare Occupations", width=280):
            _sidebar()

        with ui.card(fill=True, fillable=True):
            ui.card_header("Occupations Summary")

            @render.ui
            def comp_summary_table() -> ui.Tag:
                """Show the employment summary."""
                summary = year_data()[0]
                if summary.is_empty():
                    return ui.p(
                        "Select up to five occupations from the sidebar to compare "
                        "employment changes and AI exposure scores.",
                        class_="text-muted p-3",
                    )
                return ui.div(
                    as_great_table_html(summary),
                    style="overflow: auto; width: 100%; height: 100%;",
                )

        chart_card(
            "comp_radar_chart",
            "AI Exposure Comparison (percentile rank)",
            "Each axis shows a percentile rank (0-100). Outer position = higher "
            "relative AI exposure than other occupations.",
            "ai_radar.png",
            lambda: build_exposure_radar(year_data()[1]),
        )
        chart_card(
            "comp_employment_chart",
            "Monthly Employment Change",
            "1-month percentage change in employment for each selected occupation.",
            "comparison_employment.png",
            lambda: build_change_chart(trend(), smooth=app_input.comp_smooth()),
        )
        chart_card(
            "comp_employment_count_chart",
            "Employment ('000)",
            "Absolute monthly employment in thousands for each selected occupation.",
            "comparison_employment_count.png",
            lambda: build_count_chart(trend(), smooth=app_input.comp_smooth()),
        )
