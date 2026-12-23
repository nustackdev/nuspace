"""State: the root of ``state.db``, what programs keep. Per node State, plus Entities.

Two slots, one addressing: both are keyed by the flat node id in ``Space``,
plane or cell, root's being the space's own::

    State
      nodes[id]                       a node's own State, flat: a Shape's slots sit under it
      entities[kind][node][key]       the root Entities of a kind, per node, by key

Keyed by node ids and nothing else: state belongs to the node, never to a
path or a run, so a renamed, moved or linked cell keeps it, and a removed one
keeps it too, readable. Entities go kind first, so a search reads one kind's
nodes and nothing else. ``key`` is set by the program: an item's only
identity, unique within its kind at that node.

The root, kind and node levels are log dicts (each lists only its own ids, in
the order they were added); a node's Entities are an ordered dict. A node's
own State is the empty :class:`NodeState`: a program's Shape sits on it,
through ``.to(ShapeRef.slot(Shape))`` or ``with_parent``. kv takes no
container as a dict value, so the Entity levels are declared ``object`` and
named as the container they are where used, with ``.to()``. That chain is
spelled once, in :mod:`nuspace.entity`; programs reach State through a cell
(``Cell.from_path(path).state(Counter)``, ``.collection(File)``).

``State`` is also the store's tag, as :class:`~nuspace.shapes.space.Space`
is the other's.
"""

from __future__ import annotations

import nu
import nustd.kv


__all__ = ["NodeState", "State"]


class NodeState(nu.Shape):
    """One node's own State, ``State.nodes[id]``. No slots: a program's Shape sits on it."""


class State(nu.Shape):
    """The root of ``state.db``, and its store's tag. Written by programs, through cells."""

    nodes = nustd.kv.LogDictRef.slot(NodeState)
    entities = nustd.kv.LogDictRef.slot(object)
