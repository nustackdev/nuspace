"""Viewport on the wire."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.uuid as uuid
from nuspace.page.facet import Command, Facet
from nustd.ui.core import Changed, ReadField


if TYPE_CHECKING:
    from nustd.ui.core import Ref


__all__ = ["ViewportRef"]


class ScrollTo(Command):
    """Scrolls once for each ``seq``, so a Page that is drawn anew does not do it again."""

    _op = "viewport.scroll_to"
    _payload_fields = ("to", "block", "smooth", "seq")


class Follow(Command):
    """Says whether the end stays in view."""

    _op = "viewport.follow"
    _payload_fields = ("mode",)


def _checked(
    command: type[Command], ref: Ref, one: nu.StrArg, known: list[str], *rest: object
) -> nu.Nu:
    says = f"this is one of {', '.join(known)}, not "
    return nu.Ensure(nu.List(known).contains(one), says, one, exc_cls=ValueError) >> command(
        ref, one, *rest
    )


class ViewportRef(Facet):
    """The Page on the screen: how far it is scrolled, and how big it is."""

    __slots__ = ()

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
        known = ["top", "bottom", "block"]
        return _checked(ScrollTo, self._ref, to, known, block, smooth, uuid.uuid4().hex())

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
        return _checked(Follow, self._ref, mode, ["bottom", "none"])
