"""Single Occupation tab: employment and AI exposure of one occupation."""

import polars as pl
from shiny import Inputs, reactive, render
from shiny.express import expressify, ui

from ..calcs import get_occ_core, get_occ_employment
from ..charts import build_change_chart, build_count_chart
from ..components import chart_card, employment_boxes, hint
from ..data import (
    GENDER_CHOICES,
    INTRO_MD,
    OCCUPATIONS,
    RECENT_YEARS,
    YEAR_MAX,
    YEAR_MIN,
    YEARS,
    lf,
)
from ..exposure_charts import build_exposure_bar


@expressify(has_docstring=True)
def _sidebar() -> None:
    """Show the tab's inputs."""
    ui.div(
        ui.img(
            src="/logos/lab.svg",
            alt="AI-Econ Lab logo",
            style="width:100%; max-width:180px;",
        ),
        style="text-align:center; margin-bottom:1rem;",
    )
    ui.markdown(INTRO_MD)
    ui.hr()
    ui.input_selectize(
        "occ_occupation",
        "Occupation",
        choices=OCCUPATIONS,
        selected=OCCUPATIONS[0],
        options={"placeholder": "Search occupation..."},
    )
    hint("SSYK 2012 major groups (9 categories).")
    ui.input_selectize(
        "occ_gender",
        "Show gender lines",
        choices=GENDER_CHOICES,
        multiple=True,
        options={"placeholder": "Select to overlay..."},
    )
    ui.input_select(
        "occ_year",
        "Year",
        choices=[str(year) for year in YEARS],
        selected=str(YEAR_MAX),
    )
    hint("Year for the AI exposure scores.")
    ui.hr()
    ui.p("Employment trend filters:", class_="fw-semibold mb-1 small")
    ui.input_slider(
        "occ_year_range",
        "Employment date range",
        min=YEAR_MIN,
        max=YEAR_MAX,
        value=RECENT_YEARS,
        sep="",
    )
    ui.input_checkbox("occ_smooth", "Apply 3-month moving average", value=False)


@expressify(has_docstring=True)
def single_tab(app_input: Inputs) -> None:
    """Show the Single Occupation tab."""

    @reactive.calc
    def core() -> tuple[dict | None, pl.DataFrame]:
        """Get the employment summary and AI exposure for the selected year."""
        return get_occ_core(lf, app_input.occ_occupation(), int(app_input.occ_year()))

    @reactive.calc
    def trend() -> pl.DataFrame:
        """Get monthly employment for the selected years and genders."""
        return get_occ_employment(
            lf,
            app_input.occ_occupation(),
            app_input.occ_year_range(),
            app_input.occ_gender(),
            smooth=app_input.occ_smooth(),
        )

    with ui.nav_panel("Single Occupation"), ui.layout_sidebar():
        with ui.sidebar(title="Single Occupation", width=280):
            _sidebar()

        @render.ui
        def occ_value_boxes() -> ui.Tag:
            """Show the employment boxes."""
            summary = core()[0]
            if summary is None:
                return ui.p(
                    "No data for the selected occupation and year.",
                    class_="text-muted p-3",
                )
            return employment_boxes(summary, app_input.occ_occupation())

        with ui.layout_columns(col_widths=12):
            chart_card(
                "occ_employment_chart",
                "Monthly Employment Change",
                "Month-to-month percentage change. Values above zero indicate "
                "growth; below zero indicate decline.",
                "monthly_employment.png",
                lambda: build_change_chart(
                    trend(),
                    app_input.occ_occupation(),
                    smooth=app_input.occ_smooth(),
                ),
            )
            chart_card(
                "occ_employment_count_chart",
                "Employment ('000)",
                "Total national employment in thousands of people (all genders "
                "combined). Use 'Show gender lines' to overlay per-gender trends.",
                "monthly_employment_count.png",
                lambda: build_count_chart(
                    trend(),
                    app_input.occ_occupation(),
                    smooth=app_input.occ_smooth(),
                ),
            )
            chart_card(
                "occ_ai_bar",
                "AI Exposure by Sub-Domain",
                "Each bar shows how this occupation ranks against all others for "
                "that AI sub-domain. Higher percentile = higher relative AI exposure.",
                "ai_exposure.png",
                lambda: build_exposure_bar(
                    core()[1],
                    app_input.occ_occupation(),
                    int(app_input.occ_year()),
                ),
            )
