"""Blocks, one module each: what it keeps, its Spec and its Recipe.

- :mod:`.markdown` and :mod:`.table`: what a page is written with.
- :mod:`.media`: images, videos, sounds and other files.
- :mod:`.inputs`: a control each over one value.
- :mod:`.examples`: small programs that show what a Block can do.
"""

from . import examples, inputs, media
from .markdown import MARKDOWN, MARKDOWN_RECIPE, Text
from .table import TABLE, TABLE_RECIPE, Sheet


__all__ = ["RECIPES", "SPECS", "Sheet", "Text"]


SPECS = (MARKDOWN, TABLE, *media.SPECS, *inputs.SPECS, *examples.SPECS)

RECIPES = (
    MARKDOWN_RECIPE,
    TABLE_RECIPE,
    *media.RECIPES,
    *inputs.RECIPES,
    *examples.RECIPES,
)
