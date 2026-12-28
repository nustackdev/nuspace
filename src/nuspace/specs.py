"""The Specs and the Recipes of nuspace, as its entry points name them. Menus show the Recipes in this order."""

from __future__ import annotations

from nuspace.page import PAGE
from nuspace.std.blocks import MARKDOWN, MARKDOWN_RECIPE
from nuspace.std.pages import EMPTY_RECIPE


__all__ = ["RECIPES", "SPECS"]


SPECS = (PAGE, MARKDOWN)

RECIPES = (EMPTY_RECIPE, MARKDOWN_RECIPE)
