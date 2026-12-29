"""What is kept of a window, in the ``State`` of its cell. The open Pages are in :class:`nuspace.page.params.Opened`."""

from __future__ import annotations

import nu
import nustd.kv as kv


__all__ = ["TabState"]


class TabState(nu.Shape):
    """What a window comes back with."""

    #: The Page that fills the stage.
    solo = kv.StrRef.slot()
    #: The Pages that are unfolded in the sidebar.
    unfolded = kv.PrimitiveListRef.slot()
    #: The Pages it was at, by the path each had then. So an address from before
    #: a rename or a move leads to its Page still.
    known = kv.DictRef.slot(str)
