"""The shapes of the ``Space`` store: nodes, entries, content and indexes, flat by cell id."""

from __future__ import annotations

from virtuals.views import FlatDictView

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
    """A cell itself. Says nothing about where it is. ``name`` is absent while it has none.

    An attribute is one row whatever its value, so a new value can be of another kind.
    """

    name = kv.StrRef.slot()
    cls = kv.PrimitiveListRef.slot()
    attributes = kv.DictRef.slot(object, view=FlatDictView)


class ChildIds(nu.Shape):
    """The entries under one parent: child ids in order. The value is always ``True``."""

    children = kv.OrderedDictRef.slot(bool)


class Content(nu.Shape):
    """What a cell holds of a Spec. ``args`` is Python source. Nothing writes it yet."""

    spec = kv.StrRef.slot()
    version = kv.StrRef.slot()
    args = kv.StrRef.slot()
    hash = kv.StrRef.slot()


class ChildNames(nu.Shape):
    """The names taken under one parent: name to child id."""

    ids = kv.DictRef.slot(str)


class SpecCells(nu.Shape):
    """The cells that use one Spec. The value is always ``True``."""

    ids = kv.DictRef.slot(bool)


class Indexes(nu.Shape):
    """What is found without a scan. Written in the same commit as the fact.

    - ``parents[id]``: the parent. Absent for root and a cell with no entry.
    - ``by_name[parent].ids[name]``: the child with this name.
    - ``by_spec[spec].ids[id]``: the cells that use this Spec.
    - ``detached[id]``: the cells with no entry, root aside.
    """

    parents = kv.DictRef.slot(str)
    by_name = kv.DictRef.slot(ChildNames)
    by_spec = kv.DictRef.slot(SpecCells)
    detached = kv.DictRef.slot(bool)


class Space(nu.Shape):
    """The root shape, and the tag its store is bound under."""

    info = kv.ShapeRef.slot(Info)
    nodes = kv.DictRef.slot(Node)
    entries = kv.DictRef.slot(ChildIds)
    content = kv.DictRef.slot(Content)
    indexes = kv.ShapeRef.slot(Indexes)
