"""Viewport: the plane's scroll and its size on screen. Pixels stay in the browser; only decisions cross.

``viewport.virtualize.enabled`` has the browser mount only the cells near
the view, the rest stood in for by their kept heights. It is opt-in: a cell
that leaves the DOM loses what it held there (an editor, an iframe, a form).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nuspace.utils.interactions import MintId
from nustd.ui.core import Changed, ReadField

from ._facet import Command, Facet, one_of


if TYPE_CHECKING:
    from nu.lang import BoolArg, Nu, StrArg


__all__ = [
    "FOLLOW",
    "FOLLOWS",
    "FOLLOW_BOTTOM",
    "FOLLOW_NONE",
    "NAMES",
    "RESIZED",
    "SCREEN_ENABLED",
    "SCROLL",
    "SCROLLED",
    "SCROLL_ENABLED",
    "SCROLL_TO",
    "SIZE",
    "TOS",
    "TO_BOTTOM",
    "TO_CELL",
    "TO_TOP",
    "VIRTUALIZE_ENABLED",
    "Follow",
    "ScrollTo",
    "Viewport",
]


#: Prop: the scroll is the prog's to hear and drive.
SCROLL_ENABLED = "viewport.scroll.enabled"

#: Prop: the size on screen is the prog's to hear.
SCREEN_ENABLED = "viewport.screen.enabled"

#: Prop: the browser mounts only the cells near the view.
VIRTUALIZE_ENABLED = "viewport.virtualize.enabled"

#: Report: ``{top, height, max}``, throttled by the browser.
SCROLLED = "viewport.scrolled"

#: Report: ``{w, h}``.
RESIZED = "viewport.resized"

#: Command: ``{to, cell, smooth, seq}``, one scroll a ``seq``.
SCROLL_TO = "viewport.scroll_to"

#: Command: ``{mode}``, one of :data:`FOLLOWS`.
FOLLOW = "viewport.follow"

#: Read: ``{top, height, max}``.
SCROLL = "viewport.scroll"

#: Read: ``{w, h}``.
SIZE = "viewport.size"

#: Every Viewport wire name.
NAMES = (
    SCROLL_ENABLED,
    SCREEN_ENABLED,
    VIRTUALIZE_ENABLED,
    SCROLLED,
    RESIZED,
    SCROLL_TO,
    FOLLOW,
    SCROLL,
    SIZE,
)

#: Where :data:`SCROLL_TO` goes.
TO_TOP = "top"
TO_BOTTOM = "bottom"
TO_CELL = "cell"
TOS = (TO_TOP, TO_BOTTOM, TO_CELL)

#: The body keeps its end in view as it grows; scrolling up pauses it, back at the end resumes it.
FOLLOW_BOTTOM = "bottom"

#: The body stays where the person leaves it.
FOLLOW_NONE = "none"

#: What :data:`FOLLOW` takes.
FOLLOWS = (FOLLOW_BOTTOM, FOLLOW_NONE)


class ScrollTo(Command):
    """One shot scroll, applied once per ``seq``."""

    _op = SCROLL_TO
    _payload_fields = ("to", "cell", "smooth", "seq")


class Follow(Command):
    """Whether the body follows its end."""

    _op = FOLLOW
    _payload_fields = ("mode",)


class Viewport(Facet):
    """The Viewport category of a PlaneRef."""

    __slots__ = ()

    def enable(self, scroll: BoolArg, screen: BoolArg, virtualize: BoolArg = False) -> Nu:
        """The first paint: whether the prog hears and drives the scroll, hears the size, and virtualizes."""
        return self._write(
            {SCROLL_ENABLED: scroll, SCREEN_ENABLED: screen, VIRTUALIZE_ENABLED: virtualize}
        )

    def on_scrolled(self) -> Changed:
        """Where the body is scrolled to, ``{top, height, max}``, throttled."""
        return Changed(self._ref, SCROLLED)  # type: ignore[arg-type]

    def on_resized(self) -> Changed:
        """The body's size moved: ``{w, h}``."""
        return Changed(self._ref, RESIZED)  # type: ignore[arg-type]

    def scroll_to(self, to: StrArg, cell: StrArg = "", *, smooth: BoolArg = False) -> Nu:
        """Scroll once to ``to``, one of :data:`TOS` (``cell`` named for a cell).

        Each call mints its own ``seq``, so the same command sent twice
        scrolls twice and a remount applies none again.

        Raises:
            ValueError: When it runs, on a target not in :data:`TOS`.
        """
        sent = ScrollTo(self._ref, to, cell, smooth, MintId("sc"))
        return one_of(to, TOS, "scroll target") >> sent

    def to_top(self, *, smooth: BoolArg = False) -> Nu:
        """Scroll once to the top."""
        return self.scroll_to(TO_TOP, smooth=smooth)

    def to_bottom(self, *, smooth: BoolArg = False) -> Nu:
        """Scroll once to the end."""
        return self.scroll_to(TO_BOTTOM, smooth=smooth)

    def to_cell(self, cell: StrArg, *, smooth: BoolArg = False) -> Nu:
        """Scroll once to ``cell``; it waits in the browser until the cell is drawn."""
        return self.scroll_to(TO_CELL, cell, smooth=smooth)

    def follow(self, mode: StrArg) -> Nu:
        """Follow the end as the body grows, or not.

        Raises:
            ValueError: When it runs, on a mode not in :data:`FOLLOWS`.
        """
        return one_of(mode, FOLLOWS, "follow mode") >> Follow(self._ref, mode)

    def scroll(self) -> ReadField:
        """The scroll the browser last kept, ``{top, height, max}``, NULL before any. One round trip."""
        return ReadField(self._ref, SCROLL)

    def size(self) -> ReadField:
        """The size the browser last kept, ``{w, h}``, NULL before any. One round trip."""
        return ReadField(self._ref, SIZE)
