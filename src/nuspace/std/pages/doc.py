"""The document: Blocks in rows, which people add, order and remove."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nucell.recipe import Recipe
from nuspace.page import Page, arrangement, made, membership, viewport


if TYPE_CHECKING:
    import nu


__all__ = ["DOC", "DOC_RECIPE", "Doc"]


class Doc(Page, arrangement.Layout, membership.Add, membership.Remove, viewport.Scroll):
    """A document."""


DOC = Doc.spec("page", "0.1.0")


def _doc() -> nu.Nu:
    # ``mp-proc``: each open Page is a process, its Blocks run in it.
    return made("page", cls=["page", "mp-proc"], spec="nuspace.page", version=DOC.version)


DOC_RECIPE = Recipe(
    "page",
    "An empty page. Add blocks with /, or nest pages under it.",
    _doc,
    {"title": "Empty", "icon": "lucide:file-text", "menu": "page"},
)
