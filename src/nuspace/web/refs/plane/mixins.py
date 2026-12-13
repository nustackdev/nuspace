"""The PlaneRef's mixins, the UI half of each capability: props, events, commands, state.

One name on both sides: ``Layout`` here is the UI half, nuverse's
``plane.Layout`` the driver half. A mixin is a small protocol and nothing
is enforced: every PlaneRef carries all of them (:class:`~.ref.PlaneRef`),
and the prog says which it uses in ``caps`` (:meth:`~.base.PlaneBase.set_caps`).
The browser mounts behaviour per cap, and an event nobody listens to never
leaves it.

    List       props cells (core order, maybe a window of it), more_before,
               more_after; events near_start, near_end. Reorder is a
               SpaceRef ``move``
    Layout     prop layout (rows, :mod:`.layout`); event layout {layout}
    Edit       event add {token, at, spec?} (Layout only); command created.
               Under List, add is a SpaceRef ``create``; remove and transfer
               are SpaceRef always
    Scrollbar  event scroll {top, height, max}; commands scroll_to, follow;
               state scroll
    Screen     event size {w, h}; state size

Plain classes listed before the base, as nustd.ui's capability mixins are.
Each name is defined once across them, so no mixin shadows another.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
from nuspace.utils.interactions import MintId
from nustd.ui.core import Changed, Send, Write

from .base import (
    EVENT_ADD,
    EVENT_LAYOUT,
    EVENT_NEAR_END,
    EVENT_NEAR_START,
    EVENT_SCROLL,
    EVENT_SIZE,
)


if TYPE_CHECKING:
    from nu.lang import BoolArg, ListArg, Nu, StrArg
    from nustd.ui.core.interactions import ReadField


__all__ = [
    "FOLLOWS",
    "FOLLOW_BOTTOM",
    "FOLLOW_NONE",
    "SCROLL_BOTTOM",
    "SCROLL_CELL",
    "SCROLL_TOP",
    "Created",
    "Edit",
    "Follow",
    "Layout",
    "List",
    "Screen",
    "ScrollTo",
    "Scrollbar",
]


#: ``scroll_to`` targets.
SCROLL_TOP = "top"
SCROLL_BOTTOM = "bottom"
SCROLL_CELL = "cell"

#: The body keeps its end in view as it grows; scrolling up pauses it, back at the end resumes it.
FOLLOW_BOTTOM = "bottom"

#: The body stays where the person leaves it.
FOLLOW_NONE = "none"

#: What ``follow`` takes.
FOLLOWS = (FOLLOW_BOTTOM, FOLLOW_NONE)


class ScrollTo(Send):
    """One shot scroll, applied once per ``seq``. Ships ``scroll_to``."""

    _payload_fields = ("to", "cell", "smooth", "seq")


class Follow(Send):
    """Whether the body follows its end. Ships ``follow``."""

    _payload_fields = ("mode",)


class Created(Send):
    """The answer to an ``add``: what the token became. Ships ``created``."""

    _payload_fields = ("token", "id", "name")


class List:
    """Core order is what you see: the prog paints ``cells``, the browser reorders by SpaceRef ``move``.

    ``cells`` may be a window, a run of core order: ``more_before`` and
    ``more_after`` say there is more past either end, and the browser asks
    for it with ``near_start`` and ``near_end``. What a window holds and
    how it grows is the prog's paging policy; the browser keeps the view
    where it was as ids land above.
    """

    def set_cells(self, cells: ListArg[str]) -> Nu:
        """The ids shown, in core order."""
        return Write(self, nu.Dict.of(cells=cells))  # type: ignore[arg-type]

    def set_more(self, before: BoolArg, after: BoolArg) -> Nu:
        """Whether core order runs on past the first id shown, and past the last."""
        return Write(self, nu.Dict.of(more_before=before, more_after=after))  # type: ignore[arg-type]

    def on_near_start(self) -> Changed:
        """The first id shown came near the top while ``more_before``: show earlier."""
        return Changed(self, EVENT_NEAR_START)  # type: ignore[arg-type]

    def on_near_end(self) -> Changed:
        """The last id shown came near the end while ``more_after``: show later."""
        return Changed(self, EVENT_NEAR_END)  # type: ignore[arg-type]


class Layout:
    """A layout the prog keeps: rows of cells and strips. Every cell loads."""

    def set_layout(self, rows: ListArg[dict]) -> Nu:
        """The rows (:mod:`.layout`), every one of the plane's cells in them."""
        return Write(self, nu.Dict.of(layout=rows))  # type: ignore[arg-type]

    def on_layout(self) -> Changed:
        """Each rearrangement the browser computed, whole: ``{layout}``. Its shape is checked by the prog."""
        return Changed(self, EVENT_LAYOUT)  # type: ignore[arg-type]


class Edit:
    """Membership changes. Under Layout, add is the prog's (it writes space and its rows); else SpaceRef."""

    def on_add(self) -> Changed:
        """A new cell asked for under Layout: ``{token, at, spec?}``.

        ``at`` is the whole rows with ``token`` where the cell goes; the
        prog creates it, puts the id where the token sits, keeps the rows and
        answers :meth:`created`. No ``spec``: the starter
        program.
        """
        return Changed(self, EVENT_ADD)  # type: ignore[arg-type]

    def created(self, token: StrArg, id: StrArg, name: StrArg) -> Nu:
        """Answer an ``add``: the cell ``token`` became."""
        return Created(self, token, id, name)  # type: ignore[arg-type]


class Scrollbar:
    """The prog reads and drives the body's scroll. Pixels stay in the browser; only decisions cross."""

    def on_scroll(self) -> Changed:
        """Where the body is scrolled to, ``{top, height, max}``, throttled."""
        return Changed(self, EVENT_SCROLL)  # type: ignore[arg-type]

    def current(self) -> ReadField:
        """The scroll the browser last kept, ``{top, height, max}``, NULL before any. One round trip."""
        return self._read("scroll")  # type: ignore[attr-defined]

    def scroll_to(self, to: StrArg, cell: StrArg = "", *, smooth: BoolArg = False) -> Nu:
        """Scroll once to ``to``, one of top, bottom or cell (``cell`` named).

        Each call mints its own ``seq``, so the same command sent twice
        scrolls twice and a remount applies none again.
        """
        return ScrollTo(self, to, cell, smooth, MintId("sc"))  # type: ignore[arg-type]

    def to_top(self, *, smooth: BoolArg = False) -> Nu:
        """Scroll once to the top."""
        return self.scroll_to(SCROLL_TOP, smooth=smooth)

    def to_bottom(self, *, smooth: BoolArg = False) -> Nu:
        """Scroll once to the end."""
        return self.scroll_to(SCROLL_BOTTOM, smooth=smooth)

    def to_cell(self, cell: StrArg, *, smooth: BoolArg = False) -> Nu:
        """Scroll once to ``cell``; it waits in the browser until the cell is drawn."""
        return self.scroll_to(SCROLL_CELL, cell, smooth=smooth)

    def follow(self, mode: StrArg) -> Nu:
        """Follow the end as the body grows, or not: one of :data:`FOLLOWS`."""
        return Follow(self, mode)  # type: ignore[arg-type]


class Screen:
    """The plane's size on screen, for a prog that lays out by it."""

    def on_size_change(self) -> Changed:
        """The body's size moved: ``{w, h}``."""
        return Changed(self, EVENT_SIZE)  # type: ignore[arg-type]

    def size(self) -> ReadField:
        """The size the browser last kept, ``{w, h}``, NULL before any. One round trip."""
        return self._read("size")  # type: ignore[attr-defined]
