"""``search``: every root Entity of a kind its ``match`` holds for. A full scan, node by node.

A nuspace function, never a kind's: it walks ``State.entities[kind]`` node
by node, in the order the nodes first held one, skips a removed node, and
asks the kind's ``match`` of each item there. A kind only says what a match
is (:class:`~.protocols.SupportsMatch`).

No index: every item of the kind is read. Workers import this module:
nothing here may pull in a server.
"""

from __future__ import annotations

from typing import Any, TypeVar

import nu
from nuspace.utils.reads import keys_of

from .base import Entity, kind_name
from .protocols import SupportsMatch
from .refs import collection, kind_of, nodes


__all__ = ["search"]


E = TypeVar("E", bound=Entity)


def search(kind: str | type[E], **question: Any) -> nu.List:  # noqa: ANN401
    """Every item of ``kind`` its ``match`` holds for, at every live node. A bare read.

    Its caller brackets it, eg ``nuspace.atomic(...)``. The keywords are
    ``match``'s; asked nothing, ``match`` is called with none.

    Args:
        kind: The kind, or its registered name. Its class has ``match``.
        **question: ``match``'s keywords.

    Yields:
        The hits, ``{"kind": name, "node": id, "key": key}`` each, node by
        node, each node's in its items' order.

    Raises:
        TypeError: The kind has no ``match``, at build.
        LookupError: ``kind`` is a name no installed package registers, at build.
    """
    cls = kind_of(kind)
    if not isinstance(cls, SupportsMatch):
        msg = f"{kind_name(cls)} has no match: it cannot be searched"
        raise TypeError(msg)
    name = kind_name(cls)

    def at(node: nu.Str) -> nu.Nu:
        held = collection(cls, node)

        def hit(key: nu.ObjectRef) -> nu.Nu:
            return nu.Dict.of(kind=name, node=node, key=nu.Str(key))

        found = keys_of(held).iter().filter(lambda key: cls.match(held[nu.Str(key)], **question))
        return found.map(hit).to_list()

    live = keys_of(nodes(name)).iter().filter(_live)
    return nu.List(live.map(lambda node: at(nu.Str(node))).flatten().to_list())


def _live(node: nu.ObjectRef) -> nu.Bool:
    """Whether ``node`` is in the space, not removed. Its node is read in Space."""
    from nuspace.cell import Cell  # the cell imports this package
    from nuspace.ops.node import exists

    return exists(Cell.from_id(nu.Str(node)))
