"""Membership on the wire."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nuspace.page.facet import Command, Facet
from nustd.ui.core import Changed


if TYPE_CHECKING:
    import nu


__all__ = ["MembershipRef"]


class BlockAdded(Command):
    """Answers an add: the Block that ``token`` became, or why there is none."""

    _op = "membership.added"
    _payload_fields = ("token", "block", "error")


class MembershipRef(Facet):
    """Which Blocks a Page holds."""

    __slots__ = ()

    def on_add(self) -> Changed:
        """A new Block is asked for: ``{token, recipe, after}``, ``after`` the Block above it or ``None`` for the top."""
        return Changed(self._ref, "membership.add")

    def on_remove(self) -> Changed:
        """Blocks are to go: ``{blocks}``."""
        return Changed(self._ref, "membership.remove")

    def on_restore(self) -> Changed:
        """Blocks that were removed are to come back: ``{blocks}``."""
        return Changed(self._ref, "membership.restore")

    def on_move(self) -> Changed:
        """A Block is to go into another Cell: ``{block, into}``."""
        return Changed(self._ref, "membership.move")

    def added(self, token: nu.StrArg, *, block: nu.StrArg = "", error: nu.StrArg = "") -> nu.Nu:
        """Answer an add, with one of the two."""
        return BlockAdded(self._ref, token, block, error)
