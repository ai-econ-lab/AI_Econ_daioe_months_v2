"""Fonts and colors from _brand.yml, for charts and tables Shiny cannot theme."""

from pathlib import Path

from brand_yml import Brand

_BRAND = Brand.from_yaml(Path(__file__).resolve().parent.parent / "_brand.yml")

BODY_FONT: str = _BRAND.typography.base.family
HEADING_FONT: str = _BRAND.typography.headings.family
TEXT_COLOR: str = _BRAND.color.foreground
HEADING_COLOR: str = _BRAND.color.primary
