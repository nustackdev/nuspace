"""``Follow``: the end of the Page stays in view as it grows."""

from __future__ import annotations


__all__ = ["Follow"]


class Follow:
    """The Page opens at its end and stays there. Scrolling up pauses it, back at the end it goes on."""

    @classmethod
    def props(cls) -> dict[str, object]:
        """Begins with it. ``ref.viewport.follow()`` changes it later."""
        return {"viewport.follow": "bottom"}
