"""Viewport on the wire."""

from __future__ import annotations

import nu
import nustd.uuid as uuid
from nuspace.page.facet import Command, Facet, one_of
from nustd.ui.core import Changed, ReadField


__all__ = ["ViewportRef"]


_TARGETS = ("top", "bottom", "block")
_MODES = ("bottom", "none")


class ScrollTo(Command):
    """Scrolls once for each ``seq``, so a Page that is drawn anew does not do it again."""

    _op = "viewport.scroll_to"
    _payload_fields = ("to", "block", "smooth", "seq")


class Follow(Command):
    """Says whether the end stays in view."""

    _op = "viewport.follow"
    _payload_fields = ("mode",)


class ViewportRef(Facet):
    """The Page on the screen: how far it is scrolled, and how big it is."""

    __slots__ = ()

    def enable(
        self, scroll: nu.BoolArg, screen: nu.BoolArg, virtualize: nu.BoolArg = False
    ) -> nu.Nu:
        """Say what the browser does for a program: tell the scroll, tell the size, and draw only what is near the view."""
        said = {
            "viewport.scroll.enabled": scroll,
            "viewport.screen.enabled": screen,
            "viewport.virtualize.enabled": virtualize,
        }
        return self._write(said)

    def scroll(self) -> nu.Object:
        """Where it is scrolled to, as :meth:`on_scrolled` said last, ``None`` before that. Asks the browser."""
        return nu.Object(ReadField(self._ref, "viewport.scroll"))

    def size(self) -> nu.Object:
        """How big it is, as :meth:`on_resized` said last, ``None`` before that. Asks the browser."""
        return nu.Object(ReadField(self._ref, "viewport.size"))

    def on_scrolled(self) -> Changed:
        """It is scrolled, by whomever: ``{top, height, max}`` in pixels, ten times a second at most.

        ``top`` goes from 0 to ``max``, and ``height`` is what is in view. Needs
        :class:`~.scroll.Scroll` in the line.
        """
        return Changed(self._ref, "viewport.scrolled")

    def on_resized(self) -> Changed:
        """It opened, or has another size: ``{w, h}`` in pixels. Needs :class:`~.screen.Screen` in the line."""
        return Changed(self._ref, "viewport.resized")

    def scroll_to(
        self, to: nu.StrArg, block: nu.StrArg = "", *, smooth: nu.BoolArg = False
    ) -> nu.Nu:
        """Scroll once to ``top``, ``bottom``, or with ``block`` to the top of that one.

        Raises:
            ValueError: It is to go somewhere else.
        """
        sent = ScrollTo(self._ref, to, block, smooth, uuid.uuid4().hex())
        return one_of(to, _TARGETS, "scroll target") >> sent

    def to_top(self, *, smooth: nu.BoolArg = False) -> nu.Nu:
        """Scroll once to the top."""
        return self.scroll_to("top", smooth=smooth)

    def to_bottom(self, *, smooth: nu.BoolArg = False) -> nu.Nu:
        """Scroll once to the end."""
        return self.scroll_to("bottom", smooth=smooth)

    def to_block(self, block: nu.StrArg, *, smooth: nu.BoolArg = False) -> nu.Nu:
        """Scroll once to a Block. One that is not there yet is waited for."""
        return self.scroll_to("block", block, smooth=smooth)

    def follow(self, mode: nu.StrArg = "bottom") -> nu.Nu:
        """Keep the end in view as the Page grows, or stop that with ``none``. Needs nothing in the line.

        Raises:
            ValueError: It is neither ``bottom`` nor ``none``.
        """
        return one_of(mode, _MODES, "follow mode") >> Follow(self._ref, mode)
