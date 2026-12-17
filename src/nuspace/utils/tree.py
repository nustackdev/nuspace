"""The reads ops and places make over the tree: up from a node to root, along a chain.

Every walk is bounded by a local K, never by the space's size: path depth
going up, a node's link count across its parents. Each is a query (an
:class:`nu.StepUntil` or a reduce over a short
list), so it yields a value and sits wherever a value goes, a kv key
included.

- :func:`entry`, :func:`stamped`, :func:`parents`: one entry, its stamp, a
  node's parents.
- :func:`parent_of`: the canonical parent: a plane's one, a linked cell's
  oldest live entry (its oldest entry when every one is stamped).
- :func:`chain_of`: the canonical chain of ids from root to a node.
- :func:`chain_through`: the chain to a node reached through a plane.
- :func:`chain_term`: the chain through the entry a :class:`~nuspace.cell.Cell` reaches.
- :func:`stamped_above`: the nearest node above a plane (itself included)
  whose entry is stamped, ``""`` when its chain is live.
- :func:`alive`: whether a node is in the space: root, or reachable through
  at least one live entry under a live plane.
- :func:`no_cycle`: refuse hanging a plane under itself or below.
- :func:`path_of`: the path a chain spells, by entry names.

None brackets; the caller does.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
from nuspace.errors import Missing, Refused
from nuspace.shapes.node import ROOT
from nuspace.shapes.space import Space
from nustd.functools import reduce

from .reads import keys_of


if TYPE_CHECKING:
    import nustd.kv
    from nuspace.cell import Cell
    from nuspace.shapes.node import Entry


__all__ = [
    "alive",
    "chain_of",
    "chain_term",
    "chain_through",
    "entry",
    "no_cycle",
    "parent_of",
    "parents",
    "path_of",
    "stamped",
    "stamped_above",
]


def entry(container: nu.StrArg, node: nu.StrArg) -> Entry:
    """The entry placing ``node`` in ``container``: ``Space.entries[container].children[node]``."""
    return Space.entries[container].children[node]


def stamped(container: nu.StrArg, node: nu.StrArg) -> nu.Bool:
    """Whether the entry ``(container, node)`` carries a removal stamp. One point read."""
    return entry(container, node).removed_at.exists()


def parents(node: nu.StrArg) -> nustd.kv.LogDictRef:
    """The containers ``node`` has an entry in, live and stamped, oldest first."""
    return Space.indexes.by_node[node].ids


def parent_of(node: nu.StrArg) -> nu.Str:
    """The canonical parent of ``node``, ``""`` for root or a node in no plane.

    A plane has one parent. A cell in several planes takes its oldest live
    entry's, else its oldest entry's. Cost: O(links), one read per parent.
    """
    held = keys_of(parents(node))
    first_live = reduce(
        lambda found, c: nu.If(nu.Str(found) != "", found, nu.If(stamped(c, node), "", c)),
        held,
        "",
    )
    oldest = reduce(lambda found, c: nu.If(nu.Str(found) != "", found, c), held, "")
    return nu.Str(nu.If(nu.Str(first_live) != "", first_live, oldest))


def chain_of(node: nu.StrArg) -> nu.List:
    """The canonical chain of ids from root to ``node``: ``["root", ..., node]``.

    Climbs through :func:`parent_of`: O(depth) reads (times the link count
    at the leaf). Root's chain is ``["root"]``.

    Raises:
        Missing: No node with that id, or one with no way up to root.
    """
    climbed = nu.StepUntil(
        nu.List.of(node),
        lambda chain: nu.List.of(parent_of(nu.List(chain)[0])) + nu.List(chain),
        lambda chain: (nu.List(chain)[0] == ROOT).or_(nu.List(chain)[0] == ""),
    )
    known = Space.nodes.contains(node)
    return nu.List(
        nu.Require(
            known,
            nu.Require(
                nu.List(climbed)[0] == ROOT,
                climbed,
                nu.Str("cell ") + node + " is in no plane",
                exc_cls=Missing,
            ),
            nu.Str("no cell ") + node,
            exc_cls=Missing,
        )
    )


def chain_through(container: nu.StrArg, node: nu.StrArg) -> nu.List:
    """The chain to ``node`` reached through plane ``container``: its chain, then ``node``.

    ``container`` ``""`` (root) gives ``[node]``. Cost: as :func:`chain_of` on the container.
    """
    above = chain_of(container) + nu.List.of(node)
    return nu.List(nu.If(nu.Str(container) == "", nu.List.of(node), above))


def chain_term(cell: Cell) -> nu.List:
    """The chain through the entry ``cell`` reaches (``@id``: the canonical one). Cost: as :func:`chain_through`."""
    return nu.List(nu.let(lambda at: chain_through(nu.List(at)[0], nu.List(at)[1]), at=cell.where))


def stamped_above(plane: nu.StrArg) -> nu.Str:
    """The nearest node from ``plane`` up whose entry is stamped, ``""`` when its chain is live.

    ``plane`` itself is checked first: ``plane`` when its own entry is
    stamped, else the plane above it whose removal took it along. Climbs a
    plane's one parent a step: O(depth) reads. Root is never stamped.
    """
    walk = nu.StepUntil(
        nu.List.of(plane, ""),
        lambda at: nu.List.of(
            parent_of(nu.List(at)[0]),
            nu.If(stamped(parent_of(nu.List(at)[0]), nu.List(at)[0]), nu.List(at)[0], ""),
        ),
        lambda at: (nu.List(at)[0] == ROOT).or_(nu.List(at)[0] == "").or_(nu.List(at)[1] != ""),
    )
    return nu.Str(nu.List(walk)[1])


def alive(node: nu.StrArg) -> nu.Bool:
    """Whether ``node`` is in the space: root, or one live entry of it sits in a live plane.

    A removal stamps one entry, so a node is gone when every way down to it
    passes a stamp. Cost: O(links * depth). NULL never: an unknown id is
    not alive.
    """
    reachable = reduce(
        lambda ok, c: nu.Bool(ok).or_(
            nu.Bool(stamped(c, node)).not_().and_(stamped_above(c) == "")
        ),
        keys_of(parents(node)),
        False,
    )
    return nu.Bool(nu.If(nu.Str(node) == ROOT, True, nu.Bool(reachable)))


def no_cycle(id: nu.StrArg, parent: nu.StrArg) -> nu.Nu:
    """Refuse hanging plane ``id`` under ``parent`` when ``parent`` is ``id`` or sits below it.

    Reads ``parent``'s chain up to root: O(depth), whatever hangs below ``id``.

    Raises:
        Refused: The move would make a cycle.
    """
    cycle = nu.Contains(chain_of(parent), id)
    return nu.Reject(
        cycle, "plane ", id, " cannot move under itself or a plane below it", exc_cls=Refused
    )


def path_of(chain: nu.ListArg) -> nu.Str:
    """The path ``chain`` spells: ``/`` then each entry's name, ``"/"`` for root's chain.

    One read per entry along it: O(depth).
    """
    ids = nu.List(chain)
    spelled = reduce(
        lambda path, pair: (
            nu.Str(path) + "/" + entry(nu.Tuple(pair)[0], nu.Tuple(pair)[1]).name.fallback("")
        ),
        nu.Zip(ids[:-1], ids[1:]),
        "",
    )
    return nu.Str(nu.If(nu.Int(nu.Len(ids)) <= 1, "/", spelled))
