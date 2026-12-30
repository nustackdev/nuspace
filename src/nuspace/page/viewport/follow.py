"""``Follow``: the end of the Page stays in view as it grows."""

from __future__ import annotations

from typing import ClassVar

from .base import Viewport


__all__ = ["Follow"]


class Follow(Viewport):
    """The Page opens at its end and stays there. Scrolling up pauses it, back at the end it goes on."""

    #: As that is all it says. ``ref.viewport.follow()`` changes it later.
    follows: ClassVar[bool] = True
