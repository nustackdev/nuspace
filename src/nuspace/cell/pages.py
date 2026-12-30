"""All Pages of the space, some at a time, for whoever picks one."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv as kv
from nucell.cell import Cell, Cells
from nuspace.page import is_page

from .look import look


if TYPE_CHECKING:
    from .refs import CellsRef


__all__ = ["list_pages"]


#: How many go into one answer.
_SOME = 40


def list_pages(cells: CellsRef, token: nu.StrArg, moves: nu.StrArg, after: nu.StrArg) -> nu.Nu:
    """Answer an ask with the next Pages that the Cell ``moves`` can go to, after ``after``, or the first with ``""``.

    All but the one it is in, and those that are it or inside it.

    They come in the order nucell finds them, which says nothing of their age or their place.
    """
    moving = Cell.from_id(moves)

    def fits(cell: Cell) -> nu.Bool:
        # One that was taken out has the class still.
        there = nu.And(is_page(cell), cell.path().is_null().not_())
        return nu.And(there, cell.id != moving.parent().fallback(""), moving.contains(cell).not_())

    def said(cell: Cell) -> nu.Dict:
        return nu.Dict.of(id=cell.id, path=cell.path(), **look(cell))

    # One past them says whether there are more.
    start = nu.If(nu.Str(after) == "", None, after)
    found = Cells.by_class("page", after=start).filter(fits).take(_SOME + 1)

    def answer(found: nu.Ref) -> nu.Nu:
        some = nu.List(nu.List(found)[:_SOME])
        more = nu.List(found).len() > _SOME
        last = nu.If(more, nu.Dict(some[-1])["id"], "")
        return cells.pages_listed(token, some, last)

    return nu.let(answer, found=kv.atomic(found.map(said).to_list()))
