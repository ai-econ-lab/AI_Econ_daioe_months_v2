"""About tab: data sources, definitions and caveats."""

from shiny.express import expressify, ui

from ..data import ABOUT_MD


@expressify(has_docstring=True)
def about_tab() -> None:
    """Show the About tab."""
    with ui.nav_panel("About"), ui.card(fill=True, fillable=True):
        ui.card_header("About This Dashboard")
        ui.div(
            ui.img(
                src="/logos/lab.svg",
                alt="AI-Econ Lab logo",
                style="height:60px; display:block; margin:1rem 0 1.5rem;",
            ),
        )
        ui.markdown(ABOUT_MD)
