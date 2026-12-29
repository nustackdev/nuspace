"""What is kept of a window, in the ``State`` of its Cell.

The open Pages are in :class:`nuspace.page.params.Opened`, and how much of each
branch shows is in :class:`nuspace.cell.branch.Branches`.
"""

from __future__ import annotations

import nu
import nustd.kv as kv


__all__ = ["TabState"]


class TabState(nu.Shape):
    """What a window comes back with."""

    #: The Cell that fills the stage. A Page that runs is in ``Opened`` too.
    solo = kv.StrRef.slot()
    #: The Cells that are unfolded in the sidebar.
    unfolded = kv.PrimitiveListRef.slot()
    #: The Cells it was at, by the path each had then. So an address from before
    #: a rename or a move leads to its Cell still.
    known = kv.DictRef.slot(str)
