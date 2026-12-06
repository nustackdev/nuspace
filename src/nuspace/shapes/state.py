"""State: the root of ``state.db``, what programs keep. Plain slots per node, plus entities.

One scope: every node, plane or cell, holds its program slots directly, and
the root plane's are the space's. Entities, the part of State with a kind,
sit kind first, then node::

    State
      nodes[id]                                         a node's slots (root: the space's)
      entities_by_kind[kind].nodes[id].entries[key]     items of a kind, at a node

Keyed by the node ids in ``Space`` and nothing else: state belongs to the
node, never to a path or a run, so a renamed, moved or linked cell keeps
it, and a removed one keeps it too, readable. Entities go kind first, so a
search reads one kind's holders and nothing else. ``key`` is the item's
key, set by the program or minted: its only identity, unique within its
kind at that node.

A node's state and an item are empty Shapes: a program's own Shape, or the
kind, sits on one through ``with_parent``, typed, and nothing else shares
its keys::

    Counter.value.with_parent(State.nodes[node_id])
    Text.value.with_parent(State.entities_by_kind[kind].nodes[node_id].entries["title"])

Programs reach them through a cell (``Cell.from_path(path).state(Counter)``,
``.entity(Text)``), which builds exactly these chains.

``State`` is also the store's tag, as :class:`~nuspace.shapes.space.Space`
is the other's.
"""

from __future__ import annotations

import nu
import nustd.kv


__all__ = [
    "Entries",
    "Entry",
    "KindNodes",
    "NodeState",
    "State",
]


class NodeState(nu.Shape):
    """One node's state, ``State.nodes[id]``, plane or cell. No slots: a program's Shape sits on it."""


class Entry(nu.Shape):
    """One entity item, ``...entries[key]``. No slots: its kind sits on it."""


class Entries(nu.Shape):
    """One node's items of one kind, by key."""

    entries = nustd.kv.DictRef.slot(Entry)


class KindNodes(nu.Shape):
    """One kind's items, by the node holding them: ``entities_by_kind[kind].nodes[id]``."""

    nodes = nustd.kv.DictRef.slot(Entries)


class State(nu.Shape):
    """The root of ``state.db``, and its store's tag. Written by programs, through cells."""

    nodes = nustd.kv.DictRef.slot(NodeState)
    entities_by_kind = nustd.kv.DictRef.slot(KindNodes)
