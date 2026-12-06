"""Where a kind's items sit: one spelling of the path, and the reads the verbs build on.

Items sit kind first, then node, then key (:mod:`nuspace.shapes.state`)::

    State.entities_by_kind[kind].nodes[node].entries[key]

Items sit per node, any node: a cell, a plane, or the root plane (the
space's own). :func:`entries` is the typed mapping at one node,
:func:`address` an item's address as plain data, :func:`holders` the nodes
holding a kind's items. Each builds a ref or a read and runs nothing.

Workers import this module: nothing here may pull in a server.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
from nuspace.shapes.state import State
from nuspace.specs.registry import entity_spec, kind_name
from nuspace.utils import TypedItems, keys_of


if TYPE_CHECKING:
    import nustd.kv

    from .kinds import BaseEntity


__all__ = ["address", "entries", "held", "holders", "kind_of"]


def kind_of(kind: str | type[BaseEntity]) -> type[BaseEntity]:
    """A kind's class, found by its registered name when given one.

    Raises:
        Missing: ``kind`` is a name no installed package registers.
    """
    return entity_spec(kind).kind if isinstance(kind, str) else kind


def held(kind: type[BaseEntity], node: nu.StrArg) -> nustd.kv.DictRef:
    """One node's items of a kind, the store's own mapping, untyped. Builds a ref."""
    return State.entities_by_kind[kind_name(kind)].nodes[node].entries


def entries(kind: str | type[BaseEntity], node: nu.StrArg) -> TypedItems:
    """One node's items of a kind, by key, each typed as the kind.

    ``[key].body`` is ``Note.body.with_parent(...entries[key])``, the kind's
    slot placed under the item. The mapping is the store's own: watches
    (``on_change``), ``exists()`` and ``keys()`` act on it. A node no item
    ever landed at has no mapping yet: ``exists()`` is False. Builds a ref,
    reads nothing.

    Args:
        kind: The kind, or its registered name (``nuverse.Text``).
        node: The node's id, any ``StrArg``: a cell, a plane, or the root
            plane (the space's own items).

    Raises:
        Missing: ``kind`` is a name no installed package registers.
    """
    found = kind_of(kind)
    return TypedItems(held(found, node), found)


def address(kind: str | type[BaseEntity], node: nu.StrArg, key: nu.StrArg) -> nu.Dict:
    """An item's address as plain data: ``{"kind": name, "node": id, "key": key}``.

    What a search hit and a cell linking to an item keep, and what the
    store verbs take.

    Args:
        kind: The kind, or its registered name.
        node: The id of the node holding it.
        key: The item's key at that node.
    """
    name = kind if isinstance(kind, str) else kind_name(kind)
    return nu.Dict.of(kind=name, node=node, key=key)


def holders(kind: type[BaseEntity]) -> nu.List:
    """The ids of the nodes holding items of ``kind``, removed ones too, in id order. A bare read.

    One kind's index: ids are slugs, so the order means nothing.
    """
    return keys_of(State.entities_by_kind[kind_name(kind)].nodes)
