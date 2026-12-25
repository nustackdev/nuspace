"""``Here``: what a running program is told about its own run."""

from __future__ import annotations

import nu


__all__ = ["Here"]


class Here(nu.Shape):
    """The cell a program runs for. Given by :func:`nuspace.run.run`, as Python gives ``__file__``.

    ::

        me = Cell(Here.cell)
        me.at("../ideas")

    In a cell that is run by another, it is the inner one. Outside a run
    there is none, and reading it is a ``LookupError``.
    """

    #: The id of the cell. The same cell also after it is moved or renamed.
    cell = nu.StrRef.slot()
    #: Where the cell was when the run began, ``None`` when it was detached. Not
    #: kept up to date: ``Cell(Here.cell).path()`` is where it is now.
    path = nu.StrRef.slot()
    #: The id of the run itself, see :class:`~nuspace.run.Run`.
    run = nu.StrRef.slot()
