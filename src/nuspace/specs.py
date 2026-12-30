"""The Specs and the Recipes of nuspace, as its entry points name them. Menus show the Recipes in this order."""

from __future__ import annotations

from nuspace.std import blocks, pages
from nuspace.web import TAB, WEB, WEB_RECIPE


__all__ = ["RECIPES", "SPECS"]


SPECS = (WEB, TAB, *pages.SPECS, *blocks.SPECS)

RECIPES = (WEB_RECIPE, *pages.RECIPES, *blocks.RECIPES)
