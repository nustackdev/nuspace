"""One ordered list of ids kept in step with a browser by changes: what to send to turn one list into another.

Every ordered list the server keeps on a browser (a List plane's cells, the
explorer's cards, a sidebar branch) speaks one grammar:

    insert {ids, after}   ``ids``, in order, right after ``after`` (``""``: first).
                          An id held already moves there.
    remove {ids}          ``ids`` let go; one not held is no change.
    clear {}              nothing held.

A follower that re-reads a bounded window keeps what it sent last and
sends :func:`list_ops` of it and what it reads now. The fewest ids move:
the ones already in order stay put (the longest run of them in order),
the ones that left are removed, every other id is inserted after the one
before it, consecutive ones as one insert. Applied in order, the ops turn
``sent`` into ``ids`` whatever the browser's list held of ``sent``.

Pure, so a worker may import it.
"""

from __future__ import annotations

from bisect import bisect_left
from typing import TYPE_CHECKING, Any

import nu


if TYPE_CHECKING:
    from collections.abc import Callable


__all__ = ["INSERT", "REMOVE", "ListOps", "list_ops", "ship_ops"]


#: An op that puts ids in, ``{op, ids, after}``.
INSERT = "insert"

#: An op that lets ids go, ``{op, ids}``.
REMOVE = "remove"


def _in_order(seq: list[int]) -> set[int]:
    """The indices into ``seq`` of one longest strictly increasing run. O(n log n)."""
    tails: list[int] = []  # the index into seq ending the best run of each length
    ends: list[int] = []  # the value there, for the search
    back: list[int] = [-1] * len(seq)
    for i, v in enumerate(seq):
        k = bisect_left(ends, v)
        if k:
            back[i] = tails[k - 1]
        if k == len(tails):
            tails.append(i)
            ends.append(v)
        else:
            tails[k] = i
            ends[k] = v
    kept: set[int] = set()
    at = tails[-1] if tails else -1
    while at != -1:
        kept.add(at)
        at = back[at]
    return kept


def list_ops(sent: list[str], ids: list[str]) -> list[dict[str, Any]]:
    """The ops that turn ``sent`` into ``ids``: removes first, then inserts in ``ids`` order.

    Both lists hold each id once. An equal list gives no ops. O(n log n)
    in the longer list.
    """
    wanted = set(ids)
    gone = [i for i in sent if i not in wanted]
    held = {i: n for n, i in enumerate(x for x in sent if x in wanted)}
    common = [i for i in ids if i in held]
    stay = {common[n] for n in _in_order([held[i] for i in common])}
    ops: list[dict[str, Any]] = [{"op": REMOVE, "ids": gone}] if gone else []
    block: list[str] = []
    after = ""
    for n, i in enumerate(ids):
        if i in stay:
            if block:
                ops.append({"op": INSERT, "ids": block, "after": after})
                block = []
            continue
        if not block:
            after = ids[n - 1] if n else ""
        block.append(i)
    if block:
        ops.append({"op": INSERT, "ids": block, "after": after})
    return ops


#: :func:`list_ops` as a term: ``ListOps(sent, ids)`` yields the ops.
ListOps = nu.host(list_ops, name="ListOps")


def ship_ops(
    ops: nu.Nu,
    insert: Callable[[nu.List, nu.Str], nu.Nu],
    remove: Callable[[nu.List], nu.Nu],
) -> nu.Nu:
    """Each op ``ops`` yields (:data:`ListOps`'s), sent in order: ``insert(ids, after)`` or ``remove(ids)``."""

    def one(at: nu.Nu) -> nu.Nu:
        op = nu.Dict(at)
        ids = nu.List(op["ids"])
        put = insert(ids, nu.Str(op.get_item("after", "")))
        return nu.IfDo(op["op"] == INSERT, put, remove(ids))

    return nu.ForEachDo(ops, one)
