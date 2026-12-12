"""The undo of the browser's delete toasts, heard on the tab's toaster."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nuspace
from nuspace.cell import Cell
from nuspace.ops.brackets import atomic

from ._arms import Arms, field_ids, field_str


if TYPE_CHECKING:
    from nustd.ui.core import Ref


__all__ = ["undo_feed"]


def undo_feed(toasts: Ref) -> nu.Nu:
    """The Undos of the browser's delete toasts: a plane, or cells, restored. Never ends.

    The cells come back in one commit, in the order sent: if one cannot
    (its plane went since, its key was taken) none does, and the tab is
    told why.
    """
    arms = Arms("undo", toasts)

    def cells(ev: nu.Nu) -> nu.Nu:
        ids = field_ids(ev, "cell_ids")
        return atomic(nu.ForEachDo(ids, lambda c: nuspace.cell.restore(Cell.from_id(c))))

    return nu.ParallelAsync(
        arms.event(
            "plane.restore",
            toasts.on_restore_plane(),
            lambda ev: atomic(nuspace.cell.restore(Cell.from_id(field_str(ev, "plane_id")))),
        ),
        arms.event("cell.restore", toasts.on_restore_cells(), cells),
    )
