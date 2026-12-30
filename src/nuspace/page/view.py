"""View on the wire: how a Page looks. It is the base of each kind, and no part of a line."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .facet import Facet, one_of


if TYPE_CHECKING:
    import nu


__all__ = ["FRAMES", "WIDTHS", "ViewRef"]


#: How wide a Page is at most: to read, for a dashboard, and all there is.
WIDTHS = ("doc", "board", "full")
#: What is around a Block: its menu and its ``+``, or nothing.
FRAMES = ("full", "bare")


class ViewRef(Facet):
    """How a Page looks."""

    __slots__ = ()

    def set(self, width: nu.StrArg, frame: nu.StrArg, gutter: nu.BoolArg) -> nu.Nu:
        """Say all three, also while the Page is open.

        ::

            ref.view.set("full", "bare", False)

        Args:
            width: One of :data:`WIDTHS`.
            frame: One of :data:`FRAMES`.
            gutter: Whether there is empty space under the last Block.

        Raises:
            ValueError: There is no such width or frame. Then nothing is said.
        """
        checked = one_of(width, WIDTHS, "width") >> one_of(frame, FRAMES, "frame")
        return checked >> self._write(
            {"view.width": width, "view.frame": frame, "view.gutter": gutter}
        )
