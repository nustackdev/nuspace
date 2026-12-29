"""Arrangement on the wire."""

from __future__ import annotations

import nu
from nuspace.page.facet import Facet
from nustd.ui.core import Changed, Write


__all__ = ["ArrangementRef"]


class ArrangementRef(Facet):
    """How the Blocks of a Page sit, as rows. :mod:`.rows` has their shape."""

    __slots__ = ()

    def show_rows(self, rows: nu.ListArg[dict]) -> nu.Nu:
        """Show these rows, all of them."""
        return Write(self._ref, nu.Dict.of(**{"arrangement.rows": rows}))

    def on_reorder(self) -> Changed:
        """The Blocks are to sit otherwise: ``{rows}``, all of them."""
        return Changed(self._ref, "arrangement.reorder")
