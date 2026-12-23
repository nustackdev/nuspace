"""The three watches on one cell.

Each opens a subscription for a reactive flow such as ``nu.ReactEvery``, or
``nu.Reconcile``, which also looks once at the start::

    nu.ReactEvery(Cell.from_path("/team").on_children_change(), lambda child: ...)

A notice says "look again" and hands on an id. It is no record: one change may
give several, and a rare one is lost.

The cell is looked up once, when the subscription opens. From then on it is
about that cell, by id: it goes along when the cell is renamed, moved or
detached. When a path leads to another cell later, the subscription does not
follow. A flow that cares about the path has to open it again.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import nustd.kv as kv
from nuspace.ops.given import Given
from nuspace.store import Space


if TYPE_CHECKING:
    import nu


__all__ = ["on_change", "on_children_change", "on_entry_change"]

# A stored key is ("/", "nodes", id, "cls"), or ("/", ..., id) for the other two.


def _node(key: tuple) -> str:
    """The cell whose node was written."""
    return key[2]


def _last(key: tuple) -> str:
    """The cell a row is about."""
    return key[-1]


def on_change(cell: nu.StrArg) -> nu.Nu[Any]:
    """Told when the name, class or attributes of ``cell`` change. The body gets its id.

    Raises:
        Missing: No such cell, when it opens.
    """
    return kv.atomic(Space.nodes[Given(cell)].on_change(emit=_node))


def on_entry_change(cell: nu.StrArg) -> nu.Nu[Any]:
    """Told when ``cell`` is attached, moved, reordered or detached. The body gets its id.

    What happens to its siblings or its ancestors says nothing here.

    Raises:
        Missing: No such cell, when it opens.
    """
    return kv.atomic(Space.indexes.parents[Given(cell)].on_change(emit=_last))


def on_children_change(cell: nu.StrArg) -> nu.Nu[Any]:
    """Told when a child of ``cell`` is attached, moved, reordered or detached. The body gets the child's id.

    What a child has, its name too, says nothing here.

    Raises:
        Missing: No such cell, when it opens.
    """
    return kv.atomic(Space.entries[Given(cell)].children.on_children_change(emit=_last))
