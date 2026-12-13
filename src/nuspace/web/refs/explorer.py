"""ExplorerRef: the viewer for a plane that does not draw itself. Read-only, it runs nothing.

A browser component with no node of its own: its data rides the Slot node
(:mod:`.slot`) as ``set_explorer {info}``, the plane's facts
(:func:`nuspace.web.ops.info.plane_info`, no cell count) plus ``cells``,
each ``{id, name, classes, source}`` in order. Pushed on open and again when
the plane's prog, classes or entries change, only while the slot's viewer
is the explorer (:func:`nuspace.web.ops.viewer_of`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nuspace.web.refs._base import write


if TYPE_CHECKING:
    from nu.lang import DictArg, Nu
    from nustd.ui.core import Ref


__all__ = ["set_explorer"]


def set_explorer(slot: Ref, info: DictArg) -> Nu:
    """Hand the explorer in slot ``slot`` its facts and cells, replacing the last."""
    return write(slot, "set_explorer", info=info)
