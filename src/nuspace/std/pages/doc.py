"""The document: Blocks in rows, which people add, order and remove."""

from __future__ import annotations

from nuspace.page import Page, arrangement, membership, viewport

from ._recipe import page_recipe


__all__ = ["DOC", "DOC_RECIPE", "Doc"]


class Doc(Page, arrangement.Layout, membership.Add, membership.Remove, viewport.Scroll):
    """A document."""


DOC = Doc.spec("page", "0.1.0")

DOC_RECIPE = page_recipe(
    DOC,
    "An empty page. Add blocks with /, or nest pages under it.",
    title="Empty",
    icon="lucide:file-text",
    tags=("page",),
)
