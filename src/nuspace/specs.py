"""The Specs and the Recipes of nuspace, as its entry points name them. Menus show the Recipes in this order."""

from __future__ import annotations

from nuspace.std import blocks
from nuspace.std.pages import DOC, DOC_RECIPE
from nuspace.web import TAB, WEB, WEB_RECIPE


__all__ = ["RECIPES", "SPECS"]


SPECS = (WEB, TAB, DOC, *blocks.SPECS)

RECIPES = (WEB_RECIPE, DOC_RECIPE, *blocks.RECIPES)
