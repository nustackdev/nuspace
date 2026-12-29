"""``Virtualize``: only the Blocks near the view are drawn."""

from __future__ import annotations


__all__ = ["Virtualize"]


class Virtualize:
    """The browser draws only the Blocks near the view, and keeps the room of the others. All of them run.

    For Pages with very many. A Block that is scrolled away loses what only
    the browser had of it: a selection, a form half filled in.
    """

    @classmethod
    def props(cls) -> dict[str, object]:
        """Has the browser do it."""
        return {"viewport.virtualize.enabled": True}
