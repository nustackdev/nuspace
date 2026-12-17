"""Watches nuspace's drivers and feeds share: what wakes a pass, not what the pass does.

- :func:`follow_chain`: a pass whenever an entry or the parents of a node
  along a chain of ids change, the chain followed as it moves.
- :func:`follow_children`: one run per child of a plane, started again
  whenever that child's membership changes.

Internal: the kernel, web and nuverse import it from here. Each helper
brackets its own reads and subscriptions; the body brackets itself.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv
from nu.lang import UNSET, Unset
from nuspace.ops.node import children, has_child, on_children_change
from nuspace.shapes.node import PLANE
from nuspace.shapes.space import Space

from .policies import kept
from .tree import parents


if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from nu.lang import Arg, FloatArg, NoneArg


__all__ = ["follow_chain", "follow_children"]


def _hop(pair: nu.ObjectRef) -> nu.Nu:
    """What moves one hop ``(container, node)``: its entry (name, removal, transfer out), the node's parents."""
    hop = nu.Tuple(pair)
    container, node = nu.Str(hop[0]), nu.Str(hop[1])
    return nu.OnAny(
        Space.entries[container].children.on_child_change(node),
        parents(node).on_change(),
    )


def follow_chain(
    chain: nu.ListArg,
    body: nu.Nu,
    *,
    also: nu.Nu | Unset = UNSET,
    after: Arg[Iterable[float]] = (),
    every: FloatArg | NoneArg | Unset = UNSET,
) -> nu.Nu:
    """Run ``body`` now, and again whenever an entry or the parents of a node along ``chain`` change.

    ``chain`` yields the ids from root to a node (``chain_of(n)``, the
    chain through a Run's entry), read again and subscribed again whenever it moves: a
    transfer along it, a linked cell's canonical entry removed. A level
    flow: ``body`` gets no key, it reads what it shows and makes it right.
    Never returns.

    One subscription per hop, O(depth). A reorder, a sibling's write and a
    node's own slots wake nothing. A move of the chain costs one wake that
    finds it moved, then a fresh subscription and one pass.

    Args:
        chain: a read, bracketed here.
        body: the pass, bracketing its own reads and writes.
        also: one more subscription saying the chain may have moved, for a
            chain derived from a stored part another driver rewrites
            (``Space.runs[r].parent.on_change()``). Bracketed here.
        after: re-check offsets, as the level flows take them.
        every: seconds between standing re-checks, as the level flows take them.

    Raises:
        Whatever reading ``chain`` raises (``Missing`` for a node gone), when it runs.
    """
    current = nustd.kv.atomic(nu.List(chain))

    def held(ids: nu.ObjectRef) -> nu.Nu:
        listed = nu.List(ids)
        hops = nu.Collect(nu.Zip(listed[:-1], listed[1:]))
        change = nustd.kv.atomic(nu.OnAnyEach(hops, _hop))
        if also is not UNSET:
            change = nu.OnAny(change, nustd.kv.atomic(also))
        same = nu.List(current) == listed
        return nu.ReconcileWhile(change, same, body, after=after, every=every)

    return nu.ForeverDo(nu.let(held, ids=current))


def follow_children(
    plane: nu.StrArg,
    body: Callable[[nu.Str], nu.Nu],
    *,
    exclude_planes: nu.BoolArg = False,
) -> nu.Nu:
    """``body(child)`` per child of ``plane``, started again whenever that child's membership changes.

    Subscribed first, then the live children read (in a commit of their
    own), each started; after that, each notice of
    :func:`~nuspace.ops.node.on_children_change` (a child added, linked,
    transferred in or out, removed, restored) restarts that child's run
    only. A notice is never history: each start re-reads the child
    (:func:`~nuspace.ops.node.has_child`) and runs ``body`` only for a live
    one, so a child removed or transferred out has its run ended and none
    started. A rename, a move and a child's own slots restart nothing.
    Never returns.

    One membership change is one notice, so a live child is restarted
    only when a notice lands between the subscribe and the first read (a
    child added just then): rare, and the body re-reads what holds.

    Each child's run is kept on its own (:func:`~nuspace.utils.policies.kept`):
    a raise is reported and that child's run starts again after a backoff,
    re-reading the child first. The others are not touched.

    Cost: O(live children) at the start, then O(1) per notice whatever the
    plane holds. Two subscriptions.

    Args:
        plane: the plane's id.
        body: one live child's run, given its id. Brackets its own reads
            and writes. May never finish (a live view per child); the next
            notice for that child is what ends it.
        exclude_planes: cells only: the live child planes are not started,
            and a notice for a plane starts nothing.
    """

    def one(child: nu.Str) -> nu.Nu:
        wanted = nu.If(nu.Bool(exclude_planes), Space.nodes[child].kind != PLANE, True)
        live = nustd.kv.atomic(nu.If(has_child(plane, child), wanted, False))
        return kept(nu.IfDo(live, body(child)), "follow_children", child)

    return nu.ReactLatestEach(
        nustd.kv.atomic(on_children_change(plane)),
        lambda k: one(nu.Str(k)),
        initial=nustd.kv.atomic(children(plane, exclude_planes=exclude_planes)),
    )
