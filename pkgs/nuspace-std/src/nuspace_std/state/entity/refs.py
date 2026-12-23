"""Where root entities sit: ``State.entities[kind][node][key]``, the one spelling of that chain.

kv takes no container as a dict value, so ``State.entities`` and its kind
level are declared ``object`` and named as containers here, with ``.to()``.
Every access goes through this module, so each level is always read as the
same container kind: the root and kind levels as log dicts (each lists only
its own ids, in the order they were added), a node's items as an ordered
dict of the kind's Shape.

The node is the flat id of a plane or cell, the same id ``State.nodes`` is
keyed by, never a path. Levels are made on the first write under them. A
collection never written does not exist: ``exists()`` is False, and listing
it raises.

Builds refs, reads nothing. Workers import this module: nothing here may
pull in a server.
"""

from __future__ import annotations

from typing import TypeVar

import nu
import nustd.kv
from nuspace.shapes.state import State
from nuspace.utils.reads import keys_of

from .base import Entity, kind_name


__all__ = ["collection", "erase_node", "kind_of", "nodes"]


E = TypeVar("E", bound=Entity)


def kind_of(kind: str | type[E]) -> type[E]:
    """``kind`` as a class: itself, or the installed kind registered under the name given.

    Raises:
        LookupError: ``kind`` is a name no installed package registers.
        TypeError: ``kind`` is a class but no :class:`~.base.Entity` subclass.
    """
    if isinstance(kind, str):
        from nuspace.specs.registry import entity_spec  # the registry imports this package

        return entity_spec(kind).kind
    if not (isinstance(kind, type) and issubclass(kind, Entity)):
        msg = f"{kind!r} is no Entity subclass"
        raise TypeError(msg)
    return kind


def nodes(name: nu.StrArg) -> nustd.kv.LogDictRef:
    """A kind's level, ``State.entities[name]``: its nodes, by id, in the order they first held one.

    Args:
        name: The kind's full name, any ``StrArg``: a kind need not be
            installed to be read or cleared here.
    """
    return State.entities[name].to(nustd.kv.LogDictRef.slot(object))


def collection(kind: str | type[E], node: nu.StrArg) -> nustd.kv.OrderedDictRef:
    """One node's items of ``kind``, ``State.entities[kind][node]``: an ordered dict by key, each typed as ``kind``.

    Its dict surface is the CRUD: ``[key]`` (a ``kind`` ref), ``keys()``,
    ``get_item``, ``set_item``, ``del_item``, ``contains``, ``.erase()``. A
    write to a new key adds it at the end. Builds a ref, reads nothing.

    Args:
        kind: The kind, or its registered name (``nuverse.File``).
        node: The node's id, any ``StrArg``.

    Raises:
        LookupError: ``kind`` is a name no installed package registers, at build.
        TypeError: ``kind`` is a class but no Entity subclass, at build.
    """
    cls = kind_of(kind)
    return nodes(kind_name(cls))[node].to(nustd.kv.OrderedDictRef.slot(cls))


def erase_node(node: nu.StrArg) -> nu.Nu:
    """Every item ``node`` holds, of every kind present in ``State.entities``, erased. Installed or not.

    The kinds are read when it runs, from the store: a kind whose package is
    gone is cleared too. Cost: O(kinds present + the node's items).
    """

    def one(name: nu.ObjectRef) -> nu.Nu:
        return nodes(nu.Str(name))[node].to(nustd.kv.OrderedDictRef.slot(object)).erase()

    return nu.ForEachDo(keys_of(State.entities), one)
