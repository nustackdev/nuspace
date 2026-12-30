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

    def enable(self, add: nu.BoolArg, remove: nu.BoolArg) -> nu.Nu:
        """Say before the first Block shows whether a person may add Blocks, and remove them."""
        return self._write({"membership.add.enabled": add, "membership.remove.enabled": remove})

    def set_add(self, enabled: nu.BoolArg) -> nu.Nu:
        """Let a person add Blocks, or not. With the arrangement off they come last."""
        return self._write({"membership.add.enabled": enabled})

    def set_remove(self, enabled: nu.BoolArg) -> nu.Nu:
        """Let a person remove Blocks and take them to another Page, or not."""
        return self._write({"membership.remove.enabled": enabled})

    def on_add(self) -> Changed:
        """A new Block is asked for: ``{token, recipe, at}``, ``at`` as for :meth:`~nuspace.page.arrangement.Arrangement.put`."""
        return Changed(self._ref, "membership.add")

    def on_remove(self) -> Changed:
        """Blocks are to go: ``{blocks}``."""
        return Changed(self._ref, "membership.remove")

    def on_restore(self) -> Changed:
        """Blocks that were removed are to come back: ``{blocks, at}``, where they were as the window knows it."""
        return Changed(self._ref, "membership.restore")

    def added(self, token: nu.StrArg, *, block: nu.StrArg = "", error: nu.StrArg = "") -> nu.Nu:
        """Answer an add, with one of the two."""
        return BlockAdded(self._ref, token, block, error)
