"""What is kept of a window, in the ``State`` of its Cell.

What is open is in :class:`nuspace.page.params.Opened`, and how much of each
branch shows is in :class:`nuspace.cell.branch.Branches`.
"""

from __future__ import annotations

import nu
import nustd.kv as kv


__all__ = ["TabState"]


class TabState(nu.Shape):
    """What a window comes back with."""

    #: The Cells that are unfolded in the sidebar.
    unfolded = kv.PrimitiveListRef.slot()
