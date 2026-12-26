# DAIOE Months Explorer: Swedish employment and AI exposure by occupation.
# (A docstring here would be shown on the page by Shiny Express.)

from pathlib import Path

from shiny.express import app_opts, ui
from shiny.express import input as app_input

from src.tabs.about import about_tab
from src.tabs.compare import compare_tab
from src.tabs.download import download_tab
from src.tabs.single import single_tab

app_opts(static_assets={"/logos": Path(__file__).parent / "logos"})

ui.page_opts(fillable=True, theme=ui.Theme.from_brand(__file__), lang="en")

with ui.navset_pill(id="main_tabs"):
    single_tab(app_input)
    compare_tab(app_input)
    download_tab(app_input)
    about_tab()
