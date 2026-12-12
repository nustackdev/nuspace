"""The explorer's feed: a plane's facts and cards on its slot, while the explorer draws it. Host only.

The explorer is read-only and asks nothing, so its slot is handed
:func:`~nuspace.web.ops.info.explorer_info` (``set_explorer``) on open and
again when the plane's prog, its classes or its entries change. With no cell
count: the browser counts the cards it holds. A slot the plane's own
PlaneRef draws gets nothing here: its menu asks SpaceRef ``info``. Follows
the viewer as it changes (the plane given or losing ``web``).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nuspace
from nuspace.cell import Cell
from nuspace.ops.brackets import atomic
from nuspace.shapes import Space

from ..ops import viewer_of
from ..ops.info import explorer_info
from ..shapes import VIEWER_EXPLORER, Conn


if TYPE_CHECKING:
    from ..refs.slot import SlotRef
    from ._arms import Arms


__all__ = ["explorer_feed"]


def explorer_feed(arms: Arms, node: SlotRef, sid: nu.StrArg, slot: nu.Str, plane: nu.Str) -> nu.Nu:
    """The explorer's data on slot ``slot``'s node, pushed while its viewer is the explorer. Never ends."""
    row = Space.nodes[plane]
    override = Conn.connections[sid].slots[slot].viewer.fallback("")

    def kind(at: nu.Nu) -> nu.Nu:
        explored = nu.Str(at) == VIEWER_EXPLORER
        ship = nu.let(
            lambda held: node.set_explorer(nu.Dict(held)),
            held=atomic(explorer_info(sid, slot, plane)),
        )
        # Its classes are the viewer's: a change there runs this again, whole.
        changes = [
            atomic(row.prog_version.on_change()),
            atomic(Space.entries[plane].modified_at.on_change()),
        ]
        return nu.IfDo(explored, arms.states("explorer", changes, ship))

    there = nuspace.cell.exists(Cell.from_id(plane))
    viewer = nu.If(there, viewer_of(plane, override), "")
    changed = row.classes.on_change()
    return arms.kept(nu.ReconcileLatest(atomic(viewer), atomic(changed), kind), "explorer")
