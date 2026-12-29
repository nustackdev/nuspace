"""``Screen``: the program reads how big the Page is on the screen."""

from __future__ import annotations


__all__ = ["Screen"]


class Screen:
    """The browser says how big the Page is: ``ref.viewport.on_resized()`` and ``size()``."""

    @classmethod
    def props(cls) -> dict[str, object]:
        """Has the browser say it."""
        return {"viewport.screen.enabled": True}
