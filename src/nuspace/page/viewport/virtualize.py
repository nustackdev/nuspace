"""``Virtualize``: only the Blocks near the view are drawn."""

from __future__ import annotations

from typing import ClassVar

from .base import Viewport


__all__ = ["Virtualize"]


class Virtualize(Viewport):
    """The browser draws only the Blocks near the view, and keeps the room of the others. All of them run.

    For Pages with very many. A Block that is scrolled away loses what only
    the browser had of it: a selection, a form half filled in.
    """

    #: Whether that is on from the start. ``ref.viewport.enable(...)`` changes it.
    virtualize_enabled: ClassVar[bool] = True
