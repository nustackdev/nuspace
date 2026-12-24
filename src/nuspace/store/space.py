"""The shapes of the ``Space`` store, flat by cell id.

::

    Space
    ├── info                        format, created_at
    ├── nodes[id]                   name, cls, attributes[name]
    ├── entries[id]                 children[child id], in order
    ├── content[id]                 spec, version, args
    └── indexes
        ├── parents[id]             the id of its parent
        ├── by_name[id]             ids[name of a child], the id of that child
        ├── by_spec[spec]           ids[id]
        └── detached[id]

The id of a cell is the key of ``nodes``, ``entries`` and ``content``. No record
repeats it.
"""

from __future__ import annotations

import nu
import nustd.kv as kv


__all__ = [
    "FORMAT",
    "ROOT",
    "ChildIds",
    "ChildNames",
    "Content",
    "Indexes",
    "Info",
    "Node",
    "Space",
    "SpecCells",
]


#: The store layout. A store of another format is refused.
FORMAT = 3

#: The id of the root cell.
ROOT = "root"


class Info(nu.Shape):
    """About the space as a whole."""

    format = kv.IntRef.slot()
    created_at = kv.FloatRef.slot()


class Node(nu.Shape):
    """A cell itself. Says nothing about where it is."""

    #: Absent while the cell has none.
    name = kv.StrRef.slot()
    #: Its class, a list of slugs. ``class`` is taken in Python.
    cls = kv.PrimitiveListRef.slot()
    #: By attribute name. A str, int, float or bool each.
    attributes = kv.DictRef.slot(object)


class ChildIds(nu.Shape):
    """The entries under one parent."""

    #: By child id, in order. Always ``True``.
    children = kv.OrderedDictRef.slot(bool)


class Content(nu.Shape):
    """What a cell holds of a Spec."""

    #: The id of the Spec.
    spec = kv.StrRef.slot()
    #: Of the Spec, as it was given.
    version = kv.StrRef.slot()
    #: Python source that sets ``args``, a dict. ``""`` for none.
    args = kv.StrRef.slot()


class ChildNames(nu.Shape):
    """The names taken under one parent."""

    #: By the name of a child: its id.
    ids = kv.DictRef.slot(str)


class SpecCells(nu.Shape):
    """The cells that use one Spec."""

    #: By cell id. Always ``True``.
    ids = kv.DictRef.slot(bool)


class Indexes(nu.Shape):
    """What is found without a scan. Written in the same commit as the fact."""

    #: By cell id: the id of its parent. Absent for root and a cell with no entry.
    parents = kv.DictRef.slot(str)
    #: By the id of a parent.
    by_name = kv.DictRef.slot(ChildNames)
    #: By the id of a Spec. A row stays when its last cell is gone.
    by_spec = kv.DictRef.slot(SpecCells)
    #: By the id of a cell with no entry, root aside. Always ``True``.
    detached = kv.DictRef.slot(bool)


class Space(nu.Shape):
    """The root shape, and the tag its store is bound under."""

    info = kv.ShapeRef.slot(Info)
    #: By cell id.
    nodes = kv.DictRef.slot(Node)
    #: By the id of the parent. Every cell has a row, also one with no children.
    entries = kv.DictRef.slot(ChildIds)
    #: By cell id. Only cells that have one.
    content = kv.DictRef.slot(Content)
    indexes = kv.ShapeRef.slot(Indexes)
