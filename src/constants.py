"""Domain constants shared across the app."""

METRICS: dict[str, str] = {
    "daioe_genai": "🧠 Generative AI",
    "daioe_allapps": "📚 All Applications",
    "daioe_stratgames": "♟️ Strategy Games",
    "daioe_videogames": "🎮 Video Games",
    "daioe_imgrec": "🖼️ Image Recognition",
    "daioe_imgcompr": "🧩 Image Comprehension",
    "daioe_imggen": "🎨 Image Generation",
    "daioe_readcompr": "📖 Reading Comprehension",
    "daioe_lngmod": "✍️ Language Modeling",
    "daioe_translat": "🌐 Translation",
    "daioe_speechrec": "🎙️ Speech Recognition",
}

AI_WAVG_COLS: list[str] = [f"{metric}_wavg" for metric in METRICS]
AI_LEVEL_COLS: list[str] = [f"{metric}_Level_Exposure" for metric in METRICS]
AI_PCTL_COLS: list[str] = [f"pctl_{metric}_wavg" for metric in METRICS]

EXPOSURE_LABELS: dict[int, str] = {
    1: "Very Low",
    2: "Low",
    3: "Medium",
    4: "High",
    5: "Very High",
}

FIRST_COLS: list[str] = [
    "code_1",
    "occupation",
    "year",
    "month",
    "gender",
    "emp_count",
    "emp_total",
    "weight_sum",
    "chg_1m",
    "chg_3m",
    "chg_6m",
    "pct_chg_1m",
    "pct_chg_3m",
    "pct_chg_6m",
]
