"""The explorer's writes: the viewer for a plane that does not draw itself. Read-only, it runs nothing.

A browser component with no node of its own: its data rides the Slot node
(:mod:`.slot`), tagged writes, only while the slot's viewer is the
explorer (:func:`nuspace.web.ops.viewer_of`):

- ``explorer.info {info}``: the plane's facts
  (:func:`nuspace.web.ops.info.plane_info`), again when its prog or classes
  move.
- ``explorer.insert {ids, after}``, ``explorer.remove {ids}``,
  ``explorer.clear {}``: the ids of the cards it shows, a window of the
  plane's live cells in order, kept by change (the grammar is
  :mod:`.lists`). A card is a CellFrame: it watches its own entry and
  node rows in the space store (:mod:`.space`), never from here.
- ``explorer.more {more}``: whether the plane holds cells past the window.
  The browser asks for a page more with ShellRef ``explorer.page {slot}``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nuspace.web.refs._base import write


if TYPE_CHECKING:
    from nu.lang import BoolArg, DictArg, ListArg, Nu, StrArg
    from nustd.ui.core import Ref


__all__ = ["clear", "info", "insert", "more", "remove"]


def info(slot: Ref, facts: DictArg) -> Nu:
    """Hand the explorer in slot ``slot`` its plane's facts, replacing the last."""
    return write(slot, "explorer.info", info=facts)


def insert(slot: Ref, ids: ListArg[str], after: StrArg) -> Nu:
    """Cards ``ids``, in order, right after ``after`` (``""``: first). A card held already moves."""
    return write(slot, "explorer.insert", ids=ids, after=after)


def remove(slot: Ref, ids: ListArg[str]) -> Nu:
    """Cards ``ids`` let go."""
    return write(slot, "explorer.remove", ids=ids)


def clear(slot: Ref) -> Nu:
    """Every card let go."""
    return write(slot, "explorer.clear")


def more(slot: Ref, more: BoolArg) -> Nu:
    """Whether the plane holds cells past the cards shown."""
    return write(slot, "explorer.more", more=more)
