"""The navigate layer: normalized items to the entry they reach, ``(container, node)``, by kv reads.

Strict: a name or an id that finds nothing raises
:class:`~nuspace.errors.Missing`. Every read goes through Space's own refs:
:class:`Views` is a term whose children are the kv refs navigation reads,
so whatever holds it carries them on its tree (a bracket sees a Space read,
a snapshot under a State write included) and gets back their live lazy
views when it runs. :func:`navigate` then reads those views, nothing else.

Cost when it runs: one read for the anchor, one name-index get per name,
O(links) reads per ``..`` left over (the canonical parent). The container
of an id anchor is read only when something needs it: a ``..``, or a
caller asking for it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

from nu.lang import ScalarQuery
from nuspace.errors import Missing
from nuspace.shapes.node import ROOT
from nuspace.shapes.space import Space

from .path import ById, Name, Root, Through, Up


if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from nu.lang.runtime import Runtime

    from .path import Item


__all__ = ["Tree", "Views", "navigate"]


class Tree(NamedTuple):
    """The live views navigation reads, one per Space level it touches."""

    nodes: object
    entries: object
    by_name: object
    by_node: object


class Views(ScalarQuery):
    """A term yielding the :class:`Tree` of live views, its children Space's own refs.

    Holds no state: every instance reads the store the run binds.
    """

    def __init__(self) -> None:
        super().__init__(Space.nodes, Space.entries, Space.indexes.by_name, Space.indexes.by_node)

    def _compile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        def thunk(rt: Runtime) -> Tree:
            return Tree(*(child(rt) for child in children))

        return thunk

    def _acompile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        async def athunk(rt: Runtime) -> Tree:
            return Tree(*[await child(rt) for child in children])

        return athunk


def _get(view: object, *keys: str) -> object:
    """``view[k1][k2]...``, or None where a level holds nothing."""
    held = view
    for key in keys:
        held = held.get(key)  # type: ignore[attr-defined]
        if held is None:
            return None
    return held


def parent_of(tree: Tree, node: str) -> str:
    """The canonical container of ``node``: its oldest live entry's, else its oldest's, else ``""``.

    A plane has one; a linked cell takes its oldest live entry. Root has none.
    """
    if node == ROOT:
        return ""
    held = _get(tree.by_node, node, "ids")
    if held is None:
        return ""
    oldest = ""
    for container in held.keys():  # type: ignore[attr-defined]
        oldest = oldest or container
        placed = _get(tree.entries, container, "children", node)
        # An entry's removal stamp: Entry.removed_at.
        if placed is not None and "removed_at" not in placed:  # type: ignore[operator]
            return str(container)
    return str(oldest)


def _start(tree: Tree, anchor: Item) -> tuple[str | None, str]:
    """The anchor's entry; None for a container not read yet."""
    if isinstance(anchor, Root):
        return "", ROOT
    if isinstance(anchor, ById):
        if anchor.id not in tree.nodes:  # type: ignore[operator]
            msg = f"no cell {anchor.id}"
            raise Missing(msg)
        return None, anchor.id
    if isinstance(anchor, Through):
        container, node = anchor.container, anchor.node
        if container == "":
            placed = node == ROOT
        else:
            placed = _get(tree.entries, container, "children", node) is not None
        if not placed:
            msg = f"cell {node} is not on plane {container or '/'}"
            raise Missing(msg)
        return container, node
    msg = f"a cell path starts at an anchor, got {anchor!r}"
    raise ValueError(msg)


def navigate(
    items: Sequence[Item], tree: Tree, *, container: bool = False
) -> tuple[str | None, str]:
    """The entry ``items`` reach, ``(container, node)``, read off ``tree``.

    Args:
        items: Normalized, as :func:`~nuspace.cell.path.parse` gives them.
        tree: The live views, what :class:`Views` yields.
        container: Read the container when navigation did not: an id
            anchor's canonical parent. Else it may come back None.

    Raises:
        Missing: An id or an entry that is not there, a name with no live
            child under it, ``..`` above root.
    """
    above, node = _start(tree, items[0])
    for item in items[1:]:
        if isinstance(item, Up):
            up = parent_of(tree, node) if above is None else above
            if up == "":
                msg = f"nothing above {'/' if node == ROOT else node} in a cell path"
                raise Missing(msg)
            above, node = None, up
        elif isinstance(item, Name):
            child = _get(tree.by_name, node, "ids", item.name)
            if not child:
                msg = f"no cell {item.name} under {node}"
                raise Missing(msg)
            above, node = node, str(child)
        else:
            msg = f"a normalized cell path has no {item!r} after its anchor"
            raise ValueError(msg)
    if container and above is None:
        above = parent_of(tree, node)
    return above, node
