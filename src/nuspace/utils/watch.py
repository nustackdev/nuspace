"""Watches nuspace's drivers and feeds share: what wakes a pass, not what the pass does.

- :func:`follow_chain`: a pass whenever an entry or the parents of a node
  along a chain of ids change, the chain followed as it moves.

Internal: the kernel, web and nuverse import it from here. Each helper
brackets its own reads and subscriptions; the body brackets itself.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv
from nu.lang import UNSET, Unset
from nuspace.shapes.space import Space

from .tree import parents


if TYPE_CHECKING:
    from collections.abc import Iterable

    from nu.lang import Arg, FloatArg, NoneArg


__all__ = ["follow_chain"]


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

    ``chain`` yields the ids from root to a node (``chain_of(n)``, a run's
    ``cell``), read again and subscribed again whenever it moves: a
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
            stored chain another driver rewrites
            (``Space.runs[r].cell.on_change()``). Bracketed here.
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
