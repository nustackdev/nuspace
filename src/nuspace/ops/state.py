"""``nuspace.cell.clear_state``: the one op over State (``state.db``) a cell cannot do as a ref verb.

Programs read and write State through cells (``Cell.from_path(path).state(S)``,
``.collection(Kind)``): plain nu on the refs a cell builds. What is left here
wipes a node's whole state, its own State and its items of every kind, which
means walking the kinds present in ``State.entities``, installed or not.

It writes State and reads Space (whether the node is there), so
``nuspace.atomic`` commits it to State and reads Space from a snapshot. A
removed node keeps its state, so clearing one works.
"""

from __future__ import annotations

import nu
from nuspace.entity.refs import erase_node
from nuspace.shapes.state import State
from nuspace.utils.checks import node_known


__all__ = ["clear_state"]


def clear_state(cell: nu.StrArg) -> nu.Nu:
    """Wipe a node's state, plane or cell: its own State and its items of every kind.

    ``State.nodes[node]`` erased, and the node under each kind present in
    ``State.entities``, whether its package is installed or not. Resets a
    program to its first run. A plane's cells keep their own state; root's
    is the space's. Cost: O(its slots + its items + kinds present).

    Args:
        cell: The node id (``ref.id`` for a :class:`~nuspace.cell.Cell`).

    Raises:
        Missing: No node with that id.
    """

    def body(id: nu.Str) -> nu.Nu:
        return node_known(id) >> State.nodes[id].erase() >> erase_node(id)

    return nu.let(lambda id: body(nu.Str(id)), id=cell)
