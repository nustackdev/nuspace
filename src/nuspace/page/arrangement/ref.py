"""Arrangement on the wire: how the Blocks of a Page sit.

A Layout goes over whole, as rows, and so it comes back when somebody changes it. A List goes
over by change, never whole: ``arrangement.insert {ids, after}``, ``arrangement.remove {ids}``
and ``arrangement.clear {}``. The browser keeps the list.

A lazy List has only a part of the Blocks there. The browser asks for more with
``arrangement.near_edge {edge}`` as the view comes near one end of that part, once until the
Block at that end is another.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nuspace.page.facet import Command, Facet, one_of
from nustd.ui.core import Changed


if TYPE_CHECKING:
    import nu


__all__ = ["END", "KINDS", "LAYOUT", "LIST", "NONE", "START", "ArrangementRef"]


LIST, LAYOUT = "list", "layout"
#: That of a Page that only runs its Blocks.
NONE = "none"
#: What ``arrangement.kind`` can be.
KINDS = (LIST, LAYOUT, NONE)

#: The ends of what a lazy List has there, as ``arrangement.near_edge`` names them.
START, END = "start", "end"


class Insert(Command):
    """Puts Blocks into a List."""

    _op = "arrangement.insert"
    _payload_fields = ("ids", "after")


class Remove(Command):
    """Takes Blocks out of a List."""

    _op = "arrangement.remove"
    _payload_fields = ("ids",)


class Clear(Command):
    """Takes all Blocks out of a List."""

    _op = "arrangement.clear"
    _payload_fields = ()


class ArrangementRef(Facet):
    """How the Blocks of a Page sit: in rows, which :mod:`.rows` has the shape of, or as a list."""

    __slots__ = ()

    def enable(self, kind: nu.StrArg, enabled: nu.BoolArg, lazy: nu.BoolArg = False) -> nu.Nu:
        """Say it before the first Block shows.

        Args:
            kind: One of :data:`KINDS`.
            enabled: Whether a person may move Blocks, and make columns wider.
            lazy: For a List, whether it has only a part of the Blocks there.

        Raises:
            ValueError: There is no such kind.
        """
        said = {
            "arrangement.kind": kind,
            "arrangement.enabled": enabled,
            "arrangement.lazy.enabled": lazy,
        }
        return one_of(kind, KINDS, "kind") >> self._write(said)

    def set_enabled(self, enabled: nu.BoolArg) -> nu.Nu:
        """Let a person move Blocks and make columns wider, or not. What programs do is not touched."""
        return self._write({"arrangement.enabled": enabled})

    # --- a List ---

    def insert(self, ids: nu.ListArg[str], after: nu.StrArg = "") -> nu.Nu:
        """Put these right after a Block that is there, in this order, or first with ``""``.

        One that is there already moves. A List shows with its first ``insert``, so an empty one
        says ``insert([])``.
        """
        return Insert(self._ref, ids, after)

    def remove(self, ids: nu.ListArg[str]) -> nu.Nu:
        """Take these out. One that isn't there is fine."""
        return Remove(self._ref, ids)

    def clear(self) -> nu.Nu:
        """Take all out, to begin from nothing."""
        return Clear(self._ref)

    def on_near_edge(self) -> Changed:
        """The view is near an end of what a lazy List has there: ``{edge}``, ``start`` or ``end``."""
        return Changed(self._ref, "arrangement.near_edge")

    # --- a Layout ---

    def show_rows(self, rows: nu.ListArg[dict]) -> nu.Nu:
        """Show these rows, all of them."""
        return self._write({"arrangement.rows": rows})

    # --- both ---

    def on_place(self) -> Changed:
        """Blocks are to go to a spot here, from this Page or another one: ``{blocks, at}``.

        ``at`` is what :meth:`~.base.Arrangement.put` takes. With no Blocks and all rows it is columns
        that have another width.
        """
        return Changed(self._ref, "arrangement.place")
