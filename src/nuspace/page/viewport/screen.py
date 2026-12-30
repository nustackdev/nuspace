"""``Screen``: the program reads how big the Page is on the screen."""

from __future__ import annotations

from typing import ClassVar

from .base import Viewport


__all__ = ["Screen"]


class Screen(Viewport):
    """The browser says how big the Page is: ``ref.viewport.on_resized()`` and ``size()``."""

    #: Whether that is on from the start. ``ref.viewport.enable(...)`` changes it.
    screen_enabled: ClassVar[bool] = True
