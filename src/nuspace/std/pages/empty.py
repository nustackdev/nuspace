"""An empty Page."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nucell.recipe import Recipe
from nuspace.page import PAGE, made


if TYPE_CHECKING:
    import nu


__all__ = ["EMPTY_RECIPE"]


def _empty() -> nu.Nu:
    # ``mp-proc``: each open Page is a process, its Blocks run in it.
    return made("page", cls=["page", "mp-proc"], spec="nuspace.page", version=PAGE.version)


EMPTY_RECIPE = Recipe(
    "page",
    "An empty page. Add blocks with /, or nest pages under it.",
    _empty,
    {"title": "Empty", "icon": "lucide:file-text", "menu": "page"},
)
