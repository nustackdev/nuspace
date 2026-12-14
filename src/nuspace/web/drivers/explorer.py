"""The explorer's feed: a plane's facts and a window of its cards on its slot, while the explorer draws it. Host only.

The explorer is read-only and asks nothing. Its slot gets, on its node
(:mod:`nuspace.web.refs.explorer`):

- **facts**: ``explorer.info``, :func:`~nuspace.web.ops.info.plane_info`,
  again when the plane's prog or its counts move.
- **cards**: a window of the plane's live cells in order, the first page
  (``Slot.window``, a page more each time the browser asks with
  ``explorer.page``). Its follower starts from ``explorer.clear`` and an
  empty list sent, then on every wake re-reads the window and ships the
  ops that turn what it sent into it (``explorer.insert``,
  ``explorer.remove``), and ``explorer.more`` when that flips. Woken by a
  child added, removed, restored or transferred, the order moving, and the
  window's size: never by a cell's own write. A card is a CellFrame: the
  browser shows it in ``slot.shown`` and its row, source included, comes
  live from there (:mod:`.cellframe`), so a rename or a prog edit reaches
  the card, not the window. Cost a wake: O(window).

A slot the plane's own PlaneRef draws gets nothing here: its menu asks
SpaceRef ``info``. Follows the viewer as it changes (the plane given or
losing ``web``); on its way out the cards are cleared.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nuspace
from nuspace.cell import Cell
from nuspace.ops.brackets import atomic
from nuspace.shapes import Space

from ..ops import viewer_of
from ..ops.info import plane_info
from ..refs.lists import ListOps, ship_ops
from ..shapes import PAGE, VIEWER_EXPLORER, Conn


if TYPE_CHECKING:
    from ..refs.slot import SlotRef
    from ._arms import Arms


__all__ = ["explorer_feed"]


def _window(sid: nu.StrArg, slot: nu.Str, plane: nu.Str) -> nu.Dict:
    """What the explorer shows: ``{ids, more}``, its first page of live cells and whether there are more. Bare read."""
    size = nu.Int(Conn.connections[sid].slots[slot].window.fallback(PAGE))
    read = nu.List(nuspace.plane.children(plane, exclude_planes=True, limit=size + 1))
    return nu.Dict.of(ids=read[:size], more=read.len() > size)


def _cards(arms: Arms, node: SlotRef, sid: nu.StrArg, slot: nu.Str, plane: nu.Str) -> nu.Nu:
    """The window of card ids, kept by change on the slot's node. Never ends; clears on its way out."""
    wake = nu.OnAny(
        nuspace.plane.on_children_change(plane),
        Space.entries[plane].children.on_order_change(),
        Conn.connections[sid].slots[slot].window.on_change(),
    )

    def follow(sent: nu.ObjectRef, more: nu.ObjectRef) -> nu.Nu:
        def ship(held: nu.ObjectRef) -> nu.Nu:
            got = nu.Dict(held)
            ids = nu.List(got["ids"])
            sends = ship_ops(
                ListOps(nu.List(sent), ids), node.explorer_insert, node.explorer_remove
            )
            flipped = nu.IfDo(
                nu.Object(got["more"]) != nu.Object(more),
                node.explorer_more(nu.Bool(got["more"])) >> more.set(got["more"]),
            )
            return sends >> sent.set(ids) >> flipped

        passed = arms.guard(nu.let(ship, held=atomic(_window(sid, slot, plane))), "cards")
        return node.explorer_clear() >> nu.Reconcile(atomic(wake), passed, after=nu.RECHECK_AFTER)

    cleared = nu.TryCatch(node.explorer_clear(), catch=lambda _: nu.Noop())
    return nu.TryCatch(nu.let(follow, sent=nu.List.create(), more=None), finally_=cleared)


def explorer_feed(arms: Arms, node: SlotRef, sid: nu.StrArg, slot: nu.Str, plane: nu.Str) -> nu.Nu:
    """The explorer's data on slot ``slot``'s node, pushed while its viewer is the explorer. Never ends."""
    row = Space.nodes[plane]
    held = Space.entries[plane]
    override = Conn.connections[sid].slots[slot].viewer.fallback("")

    def kind(at: nu.Nu) -> nu.Nu:
        explored = nu.Str(at) == VIEWER_EXPLORER
        ship = nu.let(
            lambda got: node.explorer_info(nu.Dict(got)),
            got=atomic(plane_info(sid, slot, plane)),
        )
        # Its classes are the viewer's: a change there runs this again, whole.
        changes = [
            atomic(row.prog_version.on_change()),
            atomic(held.cell_count.on_change()),
            atomic(held.plane_count.on_change()),
        ]
        facts = arms.states("explorer", changes, ship)
        cards = arms.kept(_cards(arms, node, sid, slot, plane), "cards")
        return nu.IfDo(explored, nu.ParallelAsync(facts, cards))

    there = nuspace.cell.exists(Cell.from_id(plane))
    viewer = nu.If(there, viewer_of(plane, override), "")
    changed = row.classes.on_change()
    return arms.kept(nu.ReconcileLatest(atomic(viewer), atomic(changed), kind), "explorer")
