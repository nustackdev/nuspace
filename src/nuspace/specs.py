"""The Specs and the Recipes of nuspace, as its entry points name them. Menus show the Recipes in this order."""

from __future__ import annotations

from nuspace.std.blocks import MARKDOWN, MARKDOWN_RECIPE
from nuspace.std.pages import DOC, DOC_RECIPE
from nuspace.web import TAB, WEB, WEB_RECIPE


__all__ = ["RECIPES", "SPECS"]


SPECS = (WEB, TAB, DOC, MARKDOWN)

RECIPES = (WEB_RECIPE, DOC_RECIPE, MARKDOWN_RECIPE)
