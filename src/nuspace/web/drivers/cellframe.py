"""The CellFrame driver: per slot, one arm per id the browser shows in it. Host only.

The browser mounts a CellFrame for each id a plane shows and sends the full
list per slot as SpaceRef ``shown`` (kept as ``Slot.shown``). This driver
runs ``ReconcileLatestEach`` over that list: an id shown gets its arm, an id
let go has its arm cancelled, the others are untouched. It never asks what
the plane holds: no membership read, no layout, no order. So a plane with
10k children costs what its slot shows.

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

Each ships only what differs from what it shipped last. Level, no
re-checks: a missed notification leaves a frame stale until its next change.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
from nuspace.ops.brackets import atomic
from nuspace.shapes import Space
from nuspace.utils.tree import entry

from ..ops.info import node_row, status_of
from ..shapes import Conn


if TYPE_CHECKING:
    from ..refs.space import SpaceRef
    from ._arms import Arms


__all__ = ["cellframes", "frame"]


def _node(arms: Arms, space: SpaceRef, plane: nu.Str, cell: nu.Str) -> nu.Nu:
    """One shown id's node row, or its drop, shipped when it differs from the last."""
    row = Space.nodes[cell]
    placed = entry(plane, cell)
    gone = Space.nodes.contains(cell).not_().or_(placed.removed_at.exists())

    def read(into: nu.ObjectRef) -> nu.Nu:
        held = nu.Dict.of(gone=gone, row=node_row(cell, plane, framed=True))
        return atomic(into.set(held))

    def send(held: nu.Object) -> nu.Nu:
        got = nu.Dict(held)
        dropped = space.drop_nodes(nu.List.of(cell))
        return nu.IfDo(nu.Bool(got["gone"]), dropped, space.set_nodes(nu.List.of(got["row"])))

    changes = [
        atomic(row.prog_version.on_change()),
        atomic(row.classes.on_change()),
        atomic(row.icon.on_change()),
        atomic(row.kind.on_change()),
        atomic(Space.entries[plane].children.on_child_change(cell)),
    ]
    return arms.distinct("frame", changes, read, send)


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
    return nu.ParallelAsync(_node(arms, space, plane, cell), _status(arms, space, sid, slot, cell))


def cellframes(arms: Arms, space: SpaceRef, sid: nu.StrArg, slot: nu.Str, plane: nu.Str) -> nu.Nu:
    """Every id slot ``slot`` shows, one :func:`frame` each, born and cancelled as ``shown`` moves. Never ends.

    Cost a change of ``shown``: O(shown ids), never the plane's size.
    """
    row = Conn.connections[sid].slots[slot]
    listed = nu.List(row.shown.fallback([]))
    shown = nu.List(nu.Collect(nu.Unique(nu.Iter(listed))))
    each = nu.ReconcileLatestEach(
        atomic(shown),
        atomic(row.shown.on_change()),
        lambda at: frame(arms, space, sid, slot, plane, nu.Str(at)),
    )
    return arms.kept(each, "frames")
