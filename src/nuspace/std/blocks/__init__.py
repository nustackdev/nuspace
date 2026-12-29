"""Blocks, one module each: what it keeps, its Spec and its Recipe.

- :mod:`.markdown` and :mod:`.table`: what a page is written with.
- :mod:`.inputs`: a control each over one value.
- :mod:`.examples`: small programs that show what a Block can do.
"""

from . import examples, inputs
from .markdown import MARKDOWN, MARKDOWN_RECIPE
from .table import TABLE, TABLE_RECIPE


__all__ = ["RECIPES", "SPECS"]


SPECS = (MARKDOWN, TABLE, *inputs.SPECS, *examples.SPECS)

RECIPES = (MARKDOWN_RECIPE, TABLE_RECIPE, *inputs.RECIPES, *examples.RECIPES)
