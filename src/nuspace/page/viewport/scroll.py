"""``Scroll``: the program reads the scroll and drives it."""

from __future__ import annotations


__all__ = ["Scroll"]


class Scroll:
    """The browser says where the Page is scrolled to: ``ref.viewport.on_scrolled()`` and ``scroll()``."""

    @classmethod
    def props(cls) -> dict[str, object]:
        """Has the browser say it."""
        return {"viewport.scroll.enabled": True}
