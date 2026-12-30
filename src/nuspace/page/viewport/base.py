"""``Viewport``: what ``Scroll``, ``Screen``, ``Virtualize`` and ``Follow`` have in common."""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

import nu
from nuspace.page.category import Category


if TYPE_CHECKING:
    from nuspace.page.refs import PageRunRef


__all__ = ["Viewport"]


class Viewport(Category):
    """A Page on the screen. A line may have any of the parts, and none needs another."""

    category: ClassVar[str] = "viewport"

    #: Whether the program hears of the scroll from the start.
    scroll_enabled: ClassVar[bool] = False
    #: Whether the program hears of the size from the start.
    screen_enabled: ClassVar[bool] = False
    #: Whether only the Blocks near the view are drawn from the start.
    virtualize_enabled: ClassVar[bool] = False
    #: Whether the Page opens at its end and stays there.
    follows: ClassVar[bool] = False

    @classmethod
    def enable(cls, ref: PageRunRef) -> nu.Nu:
        """Says the three switches, and then whether it follows."""
        on = (cls.scroll_enabled, cls.screen_enabled, cls.virtualize_enabled)
        follow = ref.viewport.follow() if cls.follows else nu.Noop()
        return ref.viewport.enable(*on) >> follow
