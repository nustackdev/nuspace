"""Membership: which cells a plane holds, added and removed.

Remove is SpaceRef ``remove`` always. Add under List is SpaceRef
``create`` at the anchor the List gives, one core commit. Add under Layout
is the prog's: ``membership.add`` carries the whole rows with a token where
the cell goes, the prog makes the cell, places it and answers
``membership.added``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nustd.ui.core import Changed

from ._facet import Command, Facet


if TYPE_CHECKING:
    from nu.lang import BoolArg, Nu, StrArg


__all__ = [
    "ADD",
    "ADDED",
    "ADD_ENABLED",
    "NAMES",
    "REMOVE_ENABLED",
    "Added",
    "Membership",
]


#: Prop: the browser offers adding cells.
ADD_ENABLED = "membership.add.enabled"

#: Prop: the browser offers removing cells.
REMOVE_ENABLED = "membership.remove.enabled"

#: Request, Layout: ``{token, at, spec?}``, ``at`` the whole rows with ``token`` where the cell goes.
ADD = "membership.add"

#: Command: ``{token, id, name}``, the answer to :data:`ADD`.
ADDED = "membership.added"

#: Every Membership wire name.
NAMES = (ADD_ENABLED, REMOVE_ENABLED, ADD, ADDED)


class Added(Command):
    """What an add's token became."""

    _op = ADDED
    _payload_fields = ("token", "id", "name")


class Membership(Facet):
    """The Membership category of a PlaneRef."""

    __slots__ = ()

    def enable(self, add: BoolArg, remove: BoolArg) -> Nu:
        """The first paint: whether the browser offers add and remove."""
        return self._write({ADD_ENABLED: add, REMOVE_ENABLED: remove})

    def set_add(self, enabled: BoolArg) -> Nu:
        """Offer adding cells, or not."""
        return self._write({ADD_ENABLED: enabled})

    def set_remove(self, enabled: BoolArg) -> Nu:
        """Offer removing cells, or not."""
        return self._write({REMOVE_ENABLED: enabled})

    def on_add(self) -> Changed:
        """Layout: a new cell asked for, ``{token, at, spec?}``; no ``spec`` is the starter program."""
        return Changed(self._ref, ADD)  # type: ignore[arg-type]

    def added(self, token: StrArg, id: StrArg, name: StrArg) -> Nu:
        """Answer an add: the cell ``token`` became."""
        return Added(self._ref, token, id, name)
