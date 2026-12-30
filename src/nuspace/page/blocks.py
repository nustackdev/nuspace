"""The Blocks of the Page whose program this is in: its children with the class ``block``.

One listener for a Page hears of what comes and goes, and passes on what is of its own. What the Page
does with it follows that one, and not the store. See :func:`follow_blocks`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv as kv
from nu.lang import UNSET
from nucell.cell import Cell, Cells
from nucell.run import Here

from .failing import kept


if TYPE_CHECKING:
    from nucell.tree.walk import AfterArg


__all__ = ["all_blocks", "blocks", "follow_blocks", "is_block", "on_blocks_change"]


class _Told(nu.Shape):
    """What the listener passes on, in a store that lives as long as the Run."""

    #: Another number each time a Block comes, goes or moves.
    changes = kv.IntRef.slot()
    #: All Blocks, in order. Not there when nobody needs them all.
    ids = kv.PrimitiveListRef.slot()


def is_block(cell: Cell) -> nu.Bool:
    """Whether ``cell`` is a Block on this Page."""
    here = cell.parent().fallback("") == Here.cell
    return nu.And(here, cell.cls.fallback([]).contains("block"))


def blocks(*, after: AfterArg = UNSET, reverse: nu.BoolArg = False) -> Cells:
    """All of them, in the order nucell keeps, or a part as :meth:`~nucell.cell.Cell.children` has it.

    ::

        from nuspace.page import blocks

        blocks().to_list()
        blocks(reverse=True).take(10)       # the last ones, the very last first
    """
    inside = Cell.from_id(Here.cell).children(after=after, reverse=reverse)
    return Cells(kv.atomic(inside.filter(lambda cell: cell.cls.contains("block"))))


def on_blocks_change() -> nu.Nu:
    """Told when a Block comes, goes, or gets another place. Inside :func:`follow_blocks`, as a kind of Page is.

    ::

        import nu
        from nuspace.page import blocks, on_blocks_change

        nu.Reconcile(on_blocks_change(), nu.print("there are", blocks().count()))
    """
    return kv.atomic(_Told.changes.on_change())


def all_blocks() -> tuple[nu.List, nu.Nu]:
    """The ids of all Blocks, and what tells that they are others. Read once for all who ask."""
    return nu.List(kv.atomic(_Told.ids.fallback([]))), kv.atomic(_Told.ids.on_change())


def follow_blocks(body: nu.Nu, *, all: bool = True) -> nu.Nu:
    """``body``, which can ask for :func:`on_blocks_change`, and for :func:`all_blocks` with ``all``.

    Each kind of Page has it around its program. It is for a program that is none, and draws on
    :func:`~.refs.here` itself.
    """
    me = Cell.from_id(Here.cell)
    tell = kv.atomic(_Told.changes.set(_Told.changes.fallback(0) + 1))

    def became(id: nu.Ref) -> nu.Nu:
        # It is of any Cell in the space, and there is no word of the children alone.
        return nu.IfDo(Cell.from_id(id).parent().fallback("") == Here.cell, tell)

    def write(ids: nu.Ref) -> nu.Nu:
        known = nu.And(_Told.ids.exists(), nu.List(_Told.ids.fallback([])) == nu.List(ids))
        return kv.atomic(nu.IfDo(nu.Not(known), _Told.ids.set(ids)))

    def listen(inside: nu.Ref, classes: nu.Ref) -> nu.Nu:
        arms = [nu.ReactEvery(inside, lambda _: tell), nu.ReactEvery(classes, became)]
        if not all:
            return nu.ParallelAsync(*arms, body)
        read = nu.Reconcile(on_blocks_change(), nu.let(write, ids=blocks().to_list()))
        there = nu.WaitUntil(kv.atomic(_Told.ids.on_change()), kv.atomic(_Told.ids.exists()))
        return nu.ParallelAsync(*arms, kept(read), there >> body)

    # Both are open before anything is read, so nothing falls between the two.
    heard = nu.let(
        listen, inside=me.on_children_change(), classes=Cells.on_by_class_change("block")
    )
    return nu.With(kv.memory_navigator(tags=(_Told,)), body=heard)
