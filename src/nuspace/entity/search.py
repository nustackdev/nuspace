"""``search``: the root Entities of a kind its ``match`` holds for, a window of nodes at a time.

A nuspace function, never a kind's: it walks ``State.entities[kind]`` node
by node, in the order the nodes first held one, skips a removed node, and
asks the kind's ``match`` of each item there. A kind only says what a match
is (:class:`~.protocols.SupportsMatch`).

No index: a search reads every item of the kind, so it is paged. One call
reads at most ``limit`` nodes past a cursor and says where to go on; the
caller asks again, one bracket per page. Workers import this module:
nothing here may pull in a server.
"""

from __future__ import annotations

from typing import Any, TypeVar

import nu
from nuspace.errors import Missing
from nuspace.utils.reads import keys_of

from .base import Entity, kind_name
from .protocols import SupportsMatch
from .refs import collection, kind_of, nodes


__all__ = ["SEARCH_NODES", "search"]


E = TypeVar("E", bound=Entity)

#: How many nodes one page of :func:`search` reads by default.
SEARCH_NODES = 50


def search(
    kind: str | type[E],
    *,
    after: nu.StrArg = "",
    limit: nu.IntArg = SEARCH_NODES,
    **question: Any,  # noqa: ANN401
) -> nu.Dict:
    """One page of the items of ``kind`` its ``match`` holds for: at most ``limit`` nodes past ``after``. A bare read.

    Its caller brackets it, eg ``nuspace.atomic(...)``, one bracket per
    page. The other keywords are ``match``'s; asked nothing, ``match`` is
    called with none.

    Args:
        kind: The kind, or its registered name. Its class has ``match``.
        after: The node the last page ended at, ``""`` to start.
        limit: The most nodes this page reads, removed ones included. A
            node's items are read whole, so a page is bounded by nodes, not
            by items.
        **question: ``match``'s keywords.

    Yields:
        ``{"hits": [...], "after": node}``: the hits, ``{"kind": name,
        "node": id, "key": key}`` each, node by node, each node's in its
        items' order; ``after`` the cursor for the next page, ``""`` when
        the kind is through.

    Raises:
        Missing: ``after`` holds no items of the kind any more (erased
            since, ``clear_state``): the cursor is lost, search again from
            the start.
        TypeError: The kind has no ``match``, at build.
        LookupError: ``kind`` is a name no installed package registers, at build.
    """
    cls = kind_of(kind)
    if not isinstance(cls, SupportsMatch):
        msg = f"{kind_name(cls)} has no match: it cannot be searched"
        raise TypeError(msg)
    name = kind_name(cls)
    held_nodes = nodes(name)

    def at(node: nu.Str) -> nu.Nu:
        held = collection(cls, node)

        def hit(key: nu.ObjectRef) -> nu.Nu:
            return nu.Dict.of(kind=name, node=node, key=nu.Str(key))

        found = keys_of(held).iter().filter(lambda key: cls.match(held[nu.Str(key)], **question))
        return found.map(hit).to_list()

    def paged(read: nu.ObjectRef) -> nu.Nu:
        page = nu.List(read)
        live = page.iter().filter(_live)
        hits = live.map(lambda node: at(nu.Str(node))).flatten().to_list()
        more = page.len() == limit
        return nu.Dict.of(hits=hits, after=nu.If(more, page[-1], ""))

    start = nu.Str(after) == ""
    there = held_nodes.exists()
    first = nu.If(there, nu.List(held_nodes.keys(limit=limit)), nu.Literal([]))
    on = nu.Require(
        there.and_(held_nodes.contains(after)),
        nu.List(held_nodes.keys(after=after, limit=limit)),
        nu.Str("search cursor ") + nu.Str(after) + " holds no " + name + " any more",
        exc_cls=Missing,
    )
    return nu.Dict(nu.let(paged, read=nu.If(start, first, on)))


def _live(node: nu.ObjectRef) -> nu.Bool:
    """Whether ``node`` is in the space, not removed. Its node is read in Space."""
    from nuspace.cell import Cell  # the cell imports this package
    from nuspace.ops.node import exists

    return exists(Cell.from_id(nu.Str(node)))
