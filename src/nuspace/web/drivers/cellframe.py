"""The CellFrame driver: per slot, one arm per id the browser shows in it. Host only.

The browser mounts a CellFrame for each id a plane shows and says which ids
it shows and hides as it mounts and unmounts them, ShellRef ``slot.shown``
(kept per id as ``Conn.connections[sid].shown[slot].planes[plane].ids``,
:func:`~nuspace.web.ops.show`). This driver keeps one arm per id in that
set (``ReconcileLatestEach``), re-read on each show or hide and on the
re-checks. It never asks what the plane holds: no membership read, no
layout, no order. So a plane with 10k children costs what its slot shows.

**One arm per shown id**, two watches beside each other, each writing the
space store (:mod:`nuspace.web.refs.space`):

- **the node**: its row with ``source`` and ``draws``
  (:func:`~nuspace.web.ops.info.node_row`), named by its entry in the slot's
  plane, shipped again when its prog, classes or icon move or that one
  entry does (a rename, a removal, a restore). Never a sibling's write.
  Removed from the slot's plane, or gone from the space: ``drop_nodes``.
- **the status**: following the slot's run (``Slot.run``), its exec in
  that run read on every start and end of it and on the run's end
  (:func:`~nuspace.web.ops.info.status_of`), ``set_status`` keyed by slot
  and id. Serial per run, so the newest read always lands last.

Each ships only what differs from what it shipped last, and re-reads a
few times in its first second (``nu.RECHECK_AFTER``), so a notice lost to
a fresh subscription costs a moment, not a stale frame. The set of arms is
re-read the same way, so a show whose notice was lost starts its arm late,
never not at all.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
from nuspace.ops.brackets import atomic
from nuspace.ops.node import has_child
from nuspace.shapes import Space
from nuspace.utils import keys_of

from ..ops.info import node_row, status_of
from ..shapes import Conn


if TYPE_CHECKING:
    from ..refs.space import SpaceRef
    from ._arms import Arms


__all__ = ["cellframes", "frame", "row_feed"]


def row_feed(
    arms: Arms, space: SpaceRef, plane: nu.Str, cell: nu.Str, *, framed: bool, drops: bool = True
) -> nu.Nu:
    """One node's row as a child of ``plane``, or its drop, shipped when it differs from the last.

    Woken by the node's own prog, classes, icon and kind, and by its entry
    in ``plane`` (a rename, a removal, a restore, the entry put or
    deleted). Never a sibling's write. ``framed`` adds ``source`` and
    ``draws`` (a CellFrame's row). Not a live child of ``plane`` (removed,
    moved away, or no node): ``drop_nodes`` when ``drops``, else nothing,
    for a list that lets the id go itself (a sidebar branch, whose plane
    may have moved to another open branch).
    """
    row = Space.nodes[cell]
    live = nu.Bool(nu.If(Space.entries.contains(plane), has_child(plane, cell), False))
    gone = Space.nodes.contains(cell).not_().or_(live.not_())

    def read(into: nu.ObjectRef) -> nu.Nu:
        held = nu.Dict.of(gone=gone, row=node_row(cell, plane, framed=framed))
        return atomic(into.set(held))

    def send(held: nu.Object) -> nu.Nu:
        got = nu.Dict(held)
        dropped = space.drop_nodes(nu.List.of(cell)) if drops else nu.Noop()
        return nu.IfDo(nu.Bool(got["gone"]), dropped, space.set_nodes(nu.List.of(got["row"])))

    changes = [
        atomic(row.prog_version.on_change()),
        atomic(row.classes.on_change()),
        atomic(row.icon.on_change()),
        atomic(row.kind.on_change()),
        atomic(Space.entries[plane].children.on_child_change(cell)),
    ]
    return arms.distinct("row", changes, read, send)


def _status(arms: Arms, space: SpaceRef, sid: nu.StrArg, slot: nu.Str, cell: nu.Str) -> nu.Nu:
    """One shown id's state in the slot's run, followed as the slot's run changes.

    No run yet reads ``""``: idle, so a slot nav has not brought up (an
    explorer slot, which never gets one) is still answered.
    """

    def watch(at: nu.Nu) -> nu.Nu:
        run = nu.Str(at)
        ex = Space.execs[run].cells[cell]

        def read(into: nu.ObjectRef) -> nu.Nu:
            got = nu.Dict(status_of(run, cell))
            return atomic(into.set(nu.Dict.of(state=got["state"], error=got["error"])))

        def send(held: nu.Object) -> nu.Nu:
            said = nu.Dict(held)
            return space.set_status(slot, cell, nu.Str(said["state"]), nu.Str(said["error"]))

        changes = [
            atomic(ex.started_at.on_change()),
            atomic(ex.ended_at.on_change()),
            atomic(Space.runs[run].ended_at.on_change()),
        ]
        return arms.distinct("status", changes, read, send)

    run_of = Conn.connections[sid].slots[slot].run
    followed = nu.ReconcileLatest(atomic(run_of.fallback("")), atomic(run_of.on_change()), watch)
    return arms.kept(followed, "status")


def frame(
    arms: Arms, space: SpaceRef, sid: nu.StrArg, slot: nu.Str, plane: nu.Str, cell: nu.Str
) -> nu.Nu:
    """One shown id in one slot: its node and its status, live. Never ends."""
    return nu.ParallelAsync(
        row_feed(arms, space, plane, cell, framed=True), _status(arms, space, sid, slot, cell)
    )


def cellframes(arms: Arms, space: SpaceRef, sid: nu.StrArg, slot: nu.Str, plane: nu.Str) -> nu.Nu:
    """Every id slot ``slot`` shows of ``plane``, one :func:`frame` each, as the browser shows and hides it. Never ends.

    The ids held are the window the browser mounts, never the plane: each
    show or hide re-reads them and starts or cancels the arms that differ,
    and a frame still held is left running. The re-checks read them again,
    so a show whose notice was lost still gets its frame. Cost: O(ids held)
    per show, hide or re-check, never the plane's size.
    """
    ids = Conn.connections[sid].shown[slot].planes[plane].ids
    held = nu.If(ids.exists(), keys_of(ids), nu.Literal([]))
    each = nu.ReconcileLatestEach(
        atomic(held),
        atomic(ids.on_children_change()),
        lambda at: frame(arms, space, sid, slot, plane, nu.Str(at)),
        after=nu.RECHECK_AFTER,
        every=nu.RECHECK_EVERY,
    )
    return arms.kept(each, "frames")
