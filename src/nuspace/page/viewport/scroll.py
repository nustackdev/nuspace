"""``Scroll``: the program reads the scroll and drives it."""

from __future__ import annotations

from typing import ClassVar

from .base import Viewport


__all__ = ["Scroll"]


class Scroll(Viewport):
    """The browser says where the Page is scrolled to: ``ref.viewport.on_scrolled()`` and ``scroll()``."""

    #: Whether that is on from the start. ``ref.viewport.enable(...)`` changes it.
    scroll_enabled: ClassVar[bool] = True
