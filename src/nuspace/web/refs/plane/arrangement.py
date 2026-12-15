"""Arrangement: how a plane's cells sit, a List in core order or a Layout of rows the prog keeps.

A List ships its cells by change, never whole: ``arrangement.insert {ids,
after}`` puts ids in right after ``after`` (``""``: first), an id held
already moving there; ``arrangement.remove {ids}`` lets them go;
``arrangement.clear {}`` lets every one go. The browser keeps the list and
redraws only the ids a command names (the grammar is
:mod:`nuspace.web.refs.lists`).

A lazy List (``arrangement.lazy.enabled``) holds a window of the cells,
not all of them: the browser asks for more on ``arrangement.near_edge
{edge}``, once per batch, when the view comes near the top (``start``) or
the bottom (``end``) of what it holds. Which edge loads, and how much, is
the prog's.

List reorder is no PlaneRef event: it writes the space only, so the
browser sends SpaceRef ``move``. Layout's rows come back whole on
``arrangement.reorder`` (drag, resize end, keyboard move) and their shape
is :mod:`.rows`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nustd.ui.core import Changed

from ._facet import Command, Facet, one_of


if TYPE_CHECKING:
    from nu.lang import BoolArg, ListArg, Nu, StrArg


__all__ = [
    "CLEAR",
    "EDGES",
    "ENABLED",
    "END",
    "INSERT",
    "KIND",
    "KINDS",
    "LAYOUT",
    "LAZY_ENABLED",
    "LIST",
    "NAMES",
    "NEAR_EDGE",
    "REMOVE",
    "REORDER",
    "ROWS",
    "START",
    "Arrangement",
    "Clear",
    "Insert",
    "Remove",
]


#: Prop: which arrangement, one of :data:`KINDS`.
KIND = "arrangement.kind"

#: Prop: drag, keyboard move and resize on or off.
ENABLED = "arrangement.enabled"

#: Command, List: ``{ids, after}``, ``ids`` in order right after ``after`` (``""``: first).
INSERT = "arrangement.insert"

#: Command, List: ``{ids}``, let go.
REMOVE = "arrangement.remove"

#: Command, List: ``{}``, every id let go.
CLEAR = "arrangement.clear"

#: Prop, Layout: the rows (:mod:`.rows`).
ROWS = "arrangement.rows"

#: Request, Layout: ``{rows}``, the whole rows the browser computed.
REORDER = "arrangement.reorder"

#: Prop, List: the browser holds a window of the cells and asks for more at an edge.
LAZY_ENABLED = "arrangement.lazy.enabled"

#: Request, List with lazy: ``{edge}``, one of :data:`EDGES`: the view came near that edge of the cells held.
NEAR_EDGE = "arrangement.near_edge"

#: Every Arrangement wire name.
NAMES = (KIND, ENABLED, INSERT, REMOVE, CLEAR, ROWS, REORDER, LAZY_ENABLED, NEAR_EDGE)

#: The arrangement kinds.
LIST = "list"
LAYOUT = "layout"
KINDS = (LIST, LAYOUT)

#: The edges :data:`NEAR_EDGE` names: the top of the cells held, and their bottom.
START = "start"
END = "end"
EDGES = (START, END)


class Insert(Command):
    """List: ids in, in order, right after an id the list holds."""

    _op = INSERT
    _payload_fields = ("ids", "after")


class Remove(Command):
    """List: ids out."""

    _op = REMOVE
    _payload_fields = ("ids",)


class Clear(Command):
    """List: every id out."""

    _op = CLEAR
    _payload_fields = ()


class Arrangement(Facet):
    """The Arrangement category of a PlaneRef."""

    __slots__ = ()

    def enable(self, kind: StrArg, enabled: BoolArg, lazy: BoolArg = False) -> Nu:
        """The first paint: which arrangement, whether it moves, and for a List whether it is lazy.

        Raises:
            ValueError: When it runs, on a kind not in :data:`KINDS`.
        """
        painted = self._write({KIND: kind, ENABLED: enabled, LAZY_ENABLED: lazy})
        return one_of(kind, KINDS, "kind") >> painted

    def set_enabled(self, enabled: BoolArg) -> Nu:
        """Turn drag, keyboard move and resize on or off."""
        return self._write({ENABLED: enabled})

    def insert(self, ids: ListArg[str], after: StrArg = "") -> Nu:
        """List: ``ids``, in order, right after ``after`` (``""``: first). An id held already moves."""
        return Insert(self._ref, ids, after)

    def remove(self, ids: ListArg[str]) -> Nu:
        """List: ``ids`` let go. One the list does not hold is no change."""
        return Remove(self._ref, ids)

    def clear(self) -> Nu:
        """List: every id let go, so the next inserts start from nothing."""
        return Clear(self._ref)

    def show_rows(self, rows: ListArg[dict]) -> Nu:
        """Layout: the rows, every one of the plane's cells in them."""
        return self._write({ROWS: rows})

    def on_reorder(self) -> Changed:
        """Layout: each rearrangement, whole, ``{rows}``. Its shape is the prog's to check."""
        return Changed(self._ref, REORDER)  # type: ignore[arg-type]

    def on_near_edge(self) -> Changed:
        """List with lazy: the view came near an edge of the cells held, ``{edge}``, once per batch there."""
        return Changed(self._ref, NEAR_EDGE)  # type: ignore[arg-type]
