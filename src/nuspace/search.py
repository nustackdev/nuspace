"""``nuspace.search``: text search over State. A marked string is indexed as a cell writes it, and found by what it says.

Three parts, over nustd's (``nustd.search`` the index, ``nustd.kv`` the
brackets that keep it and the query that checks it):

- :func:`indexed`: the rewrite ``nuspace.load`` runs on every prog it
  loads, after the selectors' transforms. Each ``set`` on an
  :class:`~nuspace.shapes.search.IndexedStrRef` leaf is wrapped in
  ``nustd.kv.Index``, each ``erase`` in ``nustd.kv.Unindex``: both run
  the write as it was and keep :data:`~nuspace.shapes.search.Search` in
  step on the way out.
- :func:`found`: a ranked page of hits for what a person typed, each
  checked against State before it is shown, and told what it is a hit of.
- :func:`where`: what a hit's path names, an entity's field or a cell
  state's slot.

A hit's ``logical`` path is the leaf's below ``State``. Two layouts, as
:mod:`nuspace.shapes.state` keeps them::

    ("entities", kind, node, key, *field)   an entity: drawn with its kind's str
    ("nodes", node, *field)                 a cell's state: drawn with the cell's path

Only what a cell's prog writes to State is indexed: a write from an op,
the kernel or a term built at run time is not, nor a whole item set
through its parent, nor a marked leaf under any other store. Index writes
wait for the State commit and are let go when it aborts; a parent erased
whole never tells its leaves, so :func:`found` reads every hit back and
drops what State no longer holds. Nothing rebuilds the index.

Workers import this module: nothing here may pull in a server.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import nu
import nustd.kv
from nuspace.entity import SupportsRepr, SupportsStr, collection
from nuspace.shapes import Space, State
from nuspace.shapes.search import IndexedStrRef, Search
from nuspace.utils.tree import chain_of, path_of


if TYPE_CHECKING:
    from collections.abc import Sequence


__all__ = ["ENTITY", "STATE", "Where", "found", "indexed", "where"]


#: What a hit is of: an entity's field, ``State.entities[kind][node][key]`` and below.
ENTITY = "entity"

#: What a hit is of: a slot of a node's own state, ``State.nodes[node]`` and below.
STATE = "state"


# --- The rewrite ------------------------------------------------------------------------


def _marked(node: nu.Nu) -> bool:
    """Whether ``node`` writes a leaf marked for the index: its slot 0 an ``IndexedStrRef`` under State."""
    ref = node._children[0] if node._children else None
    return isinstance(ref, IndexedStrRef) and ref._root_shape is State


def _kept(node: nu.Nu) -> nu.Nu:
    """``node`` wrapped to keep the index in step when it writes a marked leaf, else itself."""
    if isinstance(node, nu.shape.SetCmd) and _marked(node):
        return nustd.kv.Index(node, Search)
    if isinstance(node, nu.shape.Erase) and _marked(node):
        return nustd.kv.Unindex(node, Search)
    return node


def indexed(term: nu.Nu) -> nu.Nu:
    """``term`` with each write of an ``IndexedStrRef`` leaf kept in :data:`Search`. A transform.

    A ``set`` is wrapped in ``nustd.kv.Index``, an ``erase`` in
    ``nustd.kv.Unindex``, nothing else is touched, a marked leaf under a
    store other than State included: both yield what the
    write yields, inside whatever bracket held it. A term with no marked
    leaf comes back as it was. The rewritten term needs :data:`Search`
    bound where it runs, as every process of an open binds it.
    """
    return nu.tree.map_nodes(term, _kept)


# --- Hits -------------------------------------------------------------------------------


def where(logical: Sequence[object]) -> dict[str, Any]:
    """What the leaf at ``logical``, a path below ``State``, belongs to. Plain data, nothing read.

    Returns:
        ``{"at": ENTITY, "node", "kind", "key", "field"}`` for an entity's
        leaf, ``{"at": STATE, "node", "field"}`` for a node's own state.
        ``field`` is the path below the item or the node, a list.

    Raises:
        ValueError: A path State keeps no leaf at.
    """
    match tuple(logical):
        case ("entities", kind, node, key, *field):
            return {"at": ENTITY, "node": node, "kind": kind, "key": key, "field": field}
        case ("nodes", node, *field):
            return {"at": STATE, "node": node, "field": field}
    msg = f"no leaf of State at {tuple(logical)!r}"
    raise ValueError(msg)


#: :func:`where` of a path known only at run time.
Where = nu.host(where, name="SearchWhere")


def _drawn(kind: nu.Str, node: nu.Str, key: nu.Str) -> nu.Str:
    """The item as one line: its kind's ``str``, else its ``repr`` as text; ``""`` for a kind not installed here.

    One branch per installed kind with either, read off the registry where
    the term is built. A bare read.
    """
    from nuspace.specs import entity_specs  # the registry imports nuspace.entity

    def text(cls: Any, item: nu.Nu) -> nu.Nu:  # noqa: ANN401
        return cls.str(item) if isinstance(cls, SupportsStr) else nu.str(cls.repr(item))

    kinds = {
        name: text(spec.kind, collection(spec.kind, node)[key])
        for name, spec in entity_specs().items()
        if isinstance(spec.kind, (SupportsStr, SupportsRepr))
    }
    return nu.Str(nu.Switch(kind, kinds, default="")) if kinds else nu.Str("")


def _told(hit: nu.ObjectRef) -> nu.Dict:
    """One checked hit with what it is of: :func:`where`'s fields, ``path`` and ``label``. A bare read."""
    got = nu.Dict(hit)

    def told(at: nu.ObjectRef) -> nu.Nu:
        it = nu.Dict(at)
        node = nu.Str(it["node"])
        # The node's cell path, "" for a node Space no longer holds.
        path = nu.Str(nu.If(Space.nodes.contains(node), path_of(chain_of(node)), ""))
        entity = _drawn(nu.Str(it.get_item("kind", "")), node, nu.Str(it.get_item("key", "")))
        label = nu.If(nu.Str(it["at"]) == ENTITY, entity, path)
        return got.merge(it).merge(nu.Dict.of(path=path, label=label))

    return nu.Dict(nu.let(told, at=Where(got["logical"])))


def found(q: nu.StrArg, *, limit: nu.IntArg = 20, after: nu.IntArg | None = None) -> nu.Dict:
    """A ranked page of State's marked leaves holding every word of ``q``, each checked and told. A bare read.

    Its caller brackets it, eg ``nuspace.atomic(...)``: it reads State
    (each hit read back, an entity's item drawn) and Space (each node's
    path). Hits State no longer holds are dropped from the index on the
    way; the page is filled from the next ones.

    Args:
        q: What a person typed. Each word is matched as a prefix, all
            required; no query syntax is read.
        limit: The most hits on the page.
        after: The ``cursor`` of the page before; None for the first.

    Yields:
        ``{"hits": [...], "cursor": int | None}``, best first. A hit is the
        index's (``logical``, ``physical``, ``snippet``) with
        :func:`where`'s fields, ``path``, the node's cell path (``""`` when
        Space holds no such node), and ``label``, what heads it: an entity's
        kind's ``str`` (``""`` for a kind not installed), a cell state's path.
    """
    page = nustd.kv.IndexQuery(Search, State, q, limit=limit, after=after)

    def told(got: nu.ObjectRef) -> nu.Nu:
        held = nu.Dict(got)
        hits = nu.List(held["hits"]).iter().map(_told).to_list()
        return nu.Dict.of(hits=hits, cursor=held["cursor"])

    return nu.Dict(nu.let(told, got=page))
