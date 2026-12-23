"""The rows driver: the tab's store tables, one arm per key the browser watches. Host only.

The browser keeps four tables of rows (:data:`~nuspace.web.refs.space.TABLES`)
and says which keys it reads: SpaceRef ``watch {table, key, on}``, sent when
a key's first user appears and when its last one leaves. Nothing draws
through here: a cell's frame renders its ui path at once, and the menus,
cards, sidebar and breadcrumbs fill in as their rows land.

Two arms per tab:

- **record**: each ``watch`` is one key held or let go in the tab's
  ``Conn.connections[sid].watched.<table>`` (:func:`nuspace.web.watch`),
  one event at a time in the order sent. The keys are the state: a key
  watched twice is one key, and the tab's row going takes them all.
- **serve**: per table, one arm per key held (``ReconcileLatestEach``),
  re-read as keys come and go and on the re-checks, so a watch whose
  notice was lost starts its arm late, never not at all. Each arm follows
  its key's own data and writes its row (``set_rows``) when it differs
  from the last one written, ``drop_rows`` when its thing is gone. Never a
  sibling's write: a 1000-cell plane with no watches costs nothing here.

What wakes each key's arm, and what it reads (:mod:`nuspace.web.ops.info`):

- ``nodes``: its kind, classes, icon, system and prog version
  (:func:`~nuspace.web.ops.info.node_row`).
- ``sources``: its kind and prog version
  (:func:`~nuspace.web.ops.info.source_row`).
- ``entries``: its entry and every entry along its chain to root, followed
  as the chain moves (a rename, a removal or a transfer above it), and the
  entry landing (:func:`~nuspace.web.ops.info.entry_row`).
- ``runs``: the run's start and end, and for an exec its start, end and
  place in the live set (:func:`~nuspace.web.ops.info.run_row`).

Each re-reads a few times in its first second (``nu.RECHECK_AFTER``), so a
notice lost to a fresh subscription costs a moment, not a stale row.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
from nuspace.ops.brackets import atomic
from nuspace.shapes import Space
from nuspace.shapes.run import KEY_SEP
from nuspace.utils import keys_of
from nuspace.utils.tree import parents
from nuspace.utils.watch import follow_chain

from .. import ops as web
from ..ops.info import entry_at, entry_chain, entry_row, node_row, run_row, source_row
from ..shapes import Conn
from ._arms import Arms, field_bool, field_str


if TYPE_CHECKING:
    from collections.abc import Callable

    from nustd.ui.core import Ref

    from ..refs.space import SpaceRef


__all__ = ["rows_feed", "served"]


#: What an arm holds as its last row before it wrote any: never a row, so
#: the first read always ships, a set or a drop.
_UNSENT = "unsent"


def served(
    arms: Arms,
    space: SpaceRef,
    table: str,
    key: nu.Str,
    read: nu.Nu,
    follow: Callable[[nu.Nu], nu.Nu],
) -> nu.Nu:
    """One watched key of ``table``: ``read`` on every wake, its row written when it differs from the last.

    ``read`` yields the row, or ``None`` for a thing gone: ``drop_rows``.
    ``follow(pass)`` runs the pass now and on every wake of the key's own
    data. The first pass always writes. Never ends.
    """

    def keep(last: nu.ObjectRef) -> nu.Nu:
        def ship(held: nu.ObjectRef) -> nu.Nu:
            now = nu.Object(held)
            sent = nu.IfDo(
                now.is_(None),
                space.drop_rows(table, nu.List.of(key)),
                space.set_rows(table, nu.dict(nu.List.of(nu.List.of(key, now)))),
            )
            return nu.IfDo(now != nu.Object(last), sent >> last.set(now))

        return follow(arms.guard(nu.let(ship, held=atomic(read)), table))

    return arms.kept(nu.let(keep, last=_UNSENT), table)


def _woken(*changes: nu.Nu) -> Callable[[nu.Nu], nu.Nu]:
    """A key's follower over a few subscriptions: the pass now, then on any of them and the re-checks."""
    return lambda body: nu.Reconcile(atomic(nu.OnAny(*changes)), body, after=nu.RECHECK_AFTER)


def _node(arms: Arms, space: SpaceRef, key: nu.Str) -> nu.Nu:
    """One ``nodes`` key: the node itself, woken by its own slots only."""
    row = Space.nodes[key]
    woken = _woken(
        row.kind.on_change(),
        row.classes.on_change(),
        row.icon.on_change(),
        row.system.on_change(),
        row.prog_version.on_change(),
    )
    return served(arms, space, "nodes", key, node_row(key), woken)


def _source(arms: Arms, space: SpaceRef, key: nu.Str) -> nu.Nu:
    """One ``sources`` key: the node's prog, woken by each write of it."""
    row = Space.nodes[key]
    woken = _woken(row.kind.on_change(), row.prog_version.on_change())
    return served(arms, space, "sources", key, source_row(key), woken)


def _entry(arms: Arms, space: SpaceRef, key: nu.Str) -> nu.Nu:
    """One ``entries`` key: the entry and its chain to root, followed as the chain moves.

    The chain is read again on every wake, so a plane's key follows it
    through a transfer. Before the entry or its plane lands the chain is
    empty: the entry put, the node's parents moving or its kind written
    wakes it.
    """
    at = entry_at(key)
    parent = nu.Str(nu.If(at.len() == 2, at[0], ""))
    node = nu.Str(nu.If(at.len() == 2, at[-1], ""))
    chain = nu.List(nu.If(at.len() == 2, entry_chain(parent, node), nu.Literal([])))
    landing = nu.OnAny(
        Space.entries[parent].children.on_child_change(node),
        parents(node).on_change(),
        Space.nodes[node].kind.on_change(),
    )

    def follow(body: nu.Nu) -> nu.Nu:
        return follow_chain(chain, body, also=landing, after=nu.RECHECK_AFTER)

    return served(arms, space, "entries", key, entry_row(key), follow)


def _run(arms: Arms, space: SpaceRef, key: nu.Str) -> nu.Nu:
    """One ``runs`` key: the run's start and end, and one exec in it when the key names one."""
    split = key.partition(KEY_SEP)
    run, cell = nu.Str(split[0]), nu.Str(split[2])
    row = Space.runs[run]
    sheet = Space.execs[run]
    ex = sheet.cells[cell]
    woken = _woken(
        row.created_at.on_change(),
        row.started_at.on_change(),
        row.ended_at.on_change(),
        ex.started_at.on_change(),
        ex.ended_at.on_change(),
        sheet.live.on_child_change(cell),
    )
    return served(arms, space, "runs", key, run_row(key), woken)


def _table(
    arms: Arms,
    space: SpaceRef,
    sid: nu.StrArg,
    table: str,
    one: Callable[[Arms, SpaceRef, nu.Str], nu.Nu],
) -> nu.Nu:
    """Every key held of ``table``, one arm each, as the browser watches and lets go. Never ends.

    A key let go has its arm cancelled; the others go on untouched. Cost:
    O(keys held) per watch or re-check, never the space's size.
    """
    keys = getattr(Conn.connections[sid].watched, table)
    held = nu.If(keys.exists(), keys_of(keys), nu.Literal([]))
    each = nu.ReconcileLatestEach(
        atomic(held),
        atomic(keys.on_children_change()),
        lambda at: one(arms, space, nu.Str(at)),
        after=nu.RECHECK_AFTER,
        every=nu.RECHECK_EVERY,
    )
    return arms.kept(each, table)


def rows_feed(space: SpaceRef, sid: nu.StrArg, toasts: Ref) -> nu.Nu:
    """The store rows of one tab, live: its watches recorded, and each one served. Never ends.

    Args:
        space: The tab's SpaceRef, whose ``watch`` it hears and where the rows go.
        sid: The tab, whose row must exist before this runs.
        toasts: The tab's toast ref, where a failed watch shows.
    """
    arms = Arms("rows", toasts)

    def record(ev: nu.Nu) -> nu.Nu:
        table, key = field_str(ev, "table"), field_str(ev, "key")
        return atomic(web.watch(sid, table, key, field_bool(ev, "on")))

    return nu.ParallelAsync(
        arms.event("watch", space.on_watch(), record),
        _table(arms, space, sid, "nodes", _node),
        _table(arms, space, sid, "sources", _source),
        _table(arms, space, sid, "entries", _entry),
        _table(arms, space, sid, "runs", _run),
    )
