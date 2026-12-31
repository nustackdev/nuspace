"""The list: Blocks in the order they have in the space."""

from __future__ import annotations

from nuspace.page import Page, arrangement, membership, viewport

from ._recipe import page_recipe


__all__ = ["LIST", "LIST_RECIPE", "List"]


class List(Page, arrangement.List, membership.Add, membership.Remove, viewport.Scroll):
    """Blocks one below the other, in the order the sidebar has them. All of them run."""


LIST = List.spec("list", "0.1.0")

LIST_RECIPE = page_recipe(
    LIST,
    "Blocks one below the other, in the order they have in the sidebar.",
    title="List",
    icon="lucide:list",
    tags=("page",),
)
