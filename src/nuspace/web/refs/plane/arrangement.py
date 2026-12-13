"""Arrangement: how a plane's cells sit, a List in core order or a Layout of rows the prog keeps.

List reorder is no PlaneRef event: it writes the space only, so the
browser sends SpaceRef ``move``. Layout's rows come back whole on
``arrangement.reorder`` (drag, resize end, keyboard move) and their shape
is :mod:`.rows`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nustd.ui.core import Changed

from ._facet import Facet, one_of


if TYPE_CHECKING:
    from nu.lang import BoolArg, ListArg, Nu, StrArg


__all__ = [
    "CELLS",
    "ENABLED",
    "KIND",
    "KINDS",
    "LAYOUT",
    "LIST",
    "NAMES",
    "REORDER",
    "ROWS",
    "Arrangement",
]


#: Prop: which arrangement, one of :data:`KINDS`.
KIND = "arrangement.kind"

#: Prop: drag, keyboard move and resize on or off.
ENABLED = "arrangement.enabled"

#: Prop, List: the shown ids in core order (an executor may paint a slice).
CELLS = "arrangement.cells"

#: Prop, Layout: the rows (:mod:`.rows`).
ROWS = "arrangement.rows"

#: Request, Layout: ``{rows}``, the whole rows the browser computed.
REORDER = "arrangement.reorder"

#: Every Arrangement wire name.
NAMES = (KIND, ENABLED, CELLS, ROWS, REORDER)

#: The arrangement kinds.
LIST = "list"
LAYOUT = "layout"
KINDS = (LIST, LAYOUT)


class Arrangement(Facet):
    """The Arrangement category of a PlaneRef."""

    __slots__ = ()

    def enable(self, kind: StrArg, enabled: BoolArg) -> Nu:
        """The first paint: which arrangement, and whether it moves.

        Raises:
            ValueError: When it runs, on a kind not in :data:`KINDS`.
        """
        return one_of(kind, KINDS, "kind") >> self._write({KIND: kind, ENABLED: enabled})

    def set_enabled(self, enabled: BoolArg) -> Nu:
        """Turn drag, keyboard move and resize on or off."""
        return self._write({ENABLED: enabled})

    def show_cells(self, ids: ListArg[str]) -> Nu:
        """List: the ids shown, in core order."""
        return self._write({CELLS: ids})

    def show_rows(self, rows: ListArg[dict]) -> Nu:
        """Layout: the rows, every one of the plane's cells in them."""
        return self._write({ROWS: rows})

    def on_reorder(self) -> Changed:
        """Layout: each rearrangement, whole, ``{rows}``. Its shape is the prog's to check."""
        return Changed(self._ref, REORDER)  # type: ignore[arg-type]
