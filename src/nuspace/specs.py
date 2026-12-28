"""The Specs and the Recipes of nuspace, as its entry points name them."""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nucell.recipe import Recipe
    from nucell.spec import Spec


__all__ = ["RECIPES", "SPECS"]


SPECS: tuple[Spec, ...] = ()

RECIPES: tuple[Recipe, ...] = ()
