"""View: how the plane shows, settings on the base and no mixin. Prog-declared, no events."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ._facet import Facet, one_of


if TYPE_CHECKING:
    from nu.lang import BoolArg, Nu, StrArg


__all__ = [
    "FRAME",
    "FRAMES",
    "GUTTER",
    "NAMES",
    "WIDTH",
    "WIDTHS",
    "View",
]


#: Prop: how wide the content runs in its slot, at most, one of :data:`WIDTHS`.
WIDTH = "view.width"

#: Prop: how much of the CellFrame shows around each cell, one of :data:`FRAMES`.
FRAME = "view.frame"

#: Prop: the bottom gutter, the empty space under the last cell.
GUTTER = "view.gutter"

#: Every View wire name.
NAMES = (WIDTH, FRAME, GUTTER)

#: ``doc`` the reading measure, ``board`` a dashboard's, ``full`` the whole slot.
WIDTHS = ("doc", "board", "full")

#: ``full`` the gutter and chrome around each cell, ``bare`` the cell's own ui alone.
FRAMES = ("full", "bare")


class View(Facet):
    """The View settings of a PlaneRef."""

    __slots__ = ()

    def set(self, width: StrArg, frame: StrArg, gutter: BoolArg) -> Nu:
        """Paint the view settings, all three at once.

        Raises:
            ValueError: When it runs, on a width or a frame not listed.
        """
        checked = one_of(width, WIDTHS, "width") >> one_of(frame, FRAMES, "frame")
        return checked >> self._write({WIDTH: width, FRAME: frame, GUTTER: gutter})
