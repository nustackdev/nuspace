"""``nuspace.cell.clear_state``: the one op over State (``state.db``) a cell cannot do as a ref verb.

Programs read and write State through cells (``nuspace.at(path).state(S)``,
``.entity(Kind)``): plain nu on the refs a cell builds. What is left here
wipes a node's whole state, its plain slots and its items of every content
kind, which means walking the installed kinds. The kinds are read when the
op is built, so the walk is a fixed list, never a scan of the space.

It writes State and reads Space (whether the node is there), so
``nuspace.atomic`` commits it to State and reads Space from a snapshot. A
removed node keeps its state, so clearing one works.
"""

from __future__ import annotations

import nu
from nuspace.cell import CellRef
from nuspace.shapes.state import State
from nuspace.specs.registry import content_specs
from nuspace.utils.checks import node_known


__all__ = ["clear_state"]


def _kinds() -> tuple[str, ...]:
    """The installed content kinds' names, as the store keys them."""
    return tuple(content_specs())


def clear_state(cell: CellRef | nu.StrArg) -> nu.Nu:
    """Wipe a node's state, plane or cell: its plain slots and its items of every installed kind.

    ``State.nodes[node]`` and each ``entities_by_kind[kind].nodes[node]``
    erased. Resets a program to its first run. A plane's cells keep their
    own state; root's is the space's. Cost: O(its slots + its items), plus
    one point read per installed kind.

    Args:
        cell: A :class:`~nuspace.cell.CellRef`, or a node id.

    Raises:
        Missing: No node with that id.
    """
    node = cell.id if isinstance(cell, CellRef) else cell

    def body(id: nu.StrArg) -> nu.Nu:
        items = [State.entities_by_kind[kind].nodes[id].erase() for kind in _kinds()]
        return node_known(id) >> State.nodes[id].erase() >> nu.Sequential(nu.Noop(), *items)

    if isinstance(node, str):
        return body(node)
    return nu.let(lambda id: body(nu.Str(id)), id=node)
