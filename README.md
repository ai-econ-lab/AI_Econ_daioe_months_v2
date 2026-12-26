---
title: DAIOE Monthly Explorer
emoji: 🤖
colorFrom: indigo
colorTo: blue
sdk: docker
app_file: app.py
pinned: false
---

# DAIOE Monthly Explorer: Swedish Occupations

```mermaid
flowchart TB
    accTitle: How the data and the app are updated
    accDescr: SCB employment and DAIOE scores go through a daily pipeline of three steps. The result is saved in the data folder and published as a release. The data and the app code are tested and then sent to the live app on Hugging Face.

    employment["SCB employment"]:::data
    scores["DAIOE scores"]:::data

    subgraph pipeline["pipeline.yml, every day"]
        direction LR
        scb["pipeline/scb<br/>download employment"]:::step --> daioe["pipeline/daioe<br/>add AI scores"]:::step --> validate["pipeline/validate.py<br/>check the dataset"]:::step
    end

    dataset["data/<br/>the app's dataset"]:::data
    code["app.py, src/, md_files/<br/>the app's code and texts"]:::data
    release["Dated release<br/>for download"]:::result

    subgraph deploy["sync_to_hub.yml, on every change to main"]
        direction LR
        tests["tests.yml<br/>run all tests"]:::step --> sync["copy the app to<br/>Hugging Face"]:::step
    end

    app["Live app"]:::result

    employment --> pipeline
    scores --> pipeline
    pipeline -->|if the data changed| release
    pipeline -->|if the data changed| dataset
    dataset --> deploy
    code --> deploy
    deploy --> app

    classDef data fill:#e4e4e4,stroke:#4e4e4e,color:#1a1a1a
    classDef step fill:#ffffff,stroke:#4e4e4e,color:#1a1a1a
    classDef result fill:#dccfe9,stroke:#6a408d,color:#1a1a1a
    style pipeline fill:none,stroke:#7e7e7e
    style deploy fill:none,stroke:#7e7e7e
    linkStyle default stroke:#7e7e7e
```

Gray boxes are data and code, white boxes are steps, and purple boxes are what users see.

A dashboard that combines monthly employment in Sweden with AI exposure scores, for the nine SSYK 2012 major occupation groups. You can look at one occupation, compare up to five, or download the data.

**[Open the app](https://ai-econ-lab-months.hf.space)**. Its About tab explains the definitions and the limits of the data.

## Data

| Source | Content |
| --- | --- |
| [Labour Force Survey (AKU), SCB](https://www.statistikdatabasen.scb.se/pxweb/sv/ssd/START__AM__AM0401__AM0401I/NAKUSysselYrke2012M/) | Monthly employment by occupation and sex |
| [DAIOE](https://ai-econlab.com/daioe/) | AI exposure scores by occupation, taken from the dataset of the [years explorer](https://github.com/ai-econ-lab/AI_Econ_daioe_years_v2) |

Download the [newest dataset](https://github.com/ai-econ-lab/AI_Econ_daioe_months_v2/releases/latest/download/scb_months_lvl1.parquet) (Parquet). All versions are on the [releases page](https://github.com/ai-econ-lab/AI_Econ_daioe_months_v2/releases).

## Development

The project uses [uv](https://docs.astral.sh/uv/).

```bash
# Run the app
uv run shiny run app.py --reload

# Run the tests: the app, then the pipeline
uv run pytest
uv run --directory pipeline pytest

# Lint and format
uv tool run ruff check .
uv tool run ruff format .

# Rebuild the dataset, saved in pipeline/data/
uv run --directory pipeline python main.py
```

## How the repository is set up

- **Data:** every day, `pipeline.yml` rebuilds the dataset and checks it. If the data changed, it updates `data/` and publishes a new release.
- **App:** every change to `main` is tested and then sent to the live app. To change something, open a pull request to `main`.
- **Look:** `sync_brand.yml` copies the lab's colors and logo from [ai-econ-lab/brand](https://github.com/ai-econ-lab/brand) every day. These changes reach the live app with the next daily run of `pipeline.yml`.

| Folder | Content |
| --- | --- |
| `app.py`, `src/`, `md_files/` | The Shiny app and its texts |
| `data/` | The dataset the app reads, updated automatically |
| `pipeline/` | A separate uv project that builds the dataset; `main.py` runs both stages |
| `pipeline/scb/` | First stage: downloads employment from the SCB API |
| `pipeline/daioe/` | Second stage: adds the AI exposure scores and employment changes |
| `pipeline/notebooks/` | Walkthroughs that run each stage one step at a time |
| `pipeline/validate.py`, `pipeline/checks/` | Checks a new dataset has to pass |
| `tests/`, `pipeline/tests/` | Tests for the app and for the pipeline |

Developed by the [AI-Econ Lab](https://ai-econlab.com).
