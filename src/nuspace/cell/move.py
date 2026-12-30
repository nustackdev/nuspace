"""Moving a Cell somewhere else in the space, and which ones never move."""

from __future__ import annotations

import nu
import nustd.kv as kv
from nucell.cell import Cell
from nucell.errors import Refused
from nuspace.page import put


__all__ = ["is_fixed", "move"]


#: What runs a space is found by its path.
_OWN = ("/sys", "/web")


def is_fixed(cell: Cell) -> nu.Bool:
    """Whether ``cell`` is a Block, ``/sys`` or ``/web``. It and all inside it stay as they are."""
    return nu.Or(
        cell.cls.fallback([]).contains("block"),
        nu.List.of(*_OWN).contains(cell.path().fallback("")),
    )


def _can_change(cell: Cell) -> nu.Bool:
    """Whether ``cell`` is in the space, and neither it nor one above it :func:`is_fixed`."""
    line = nu.List.of(cell.id) + cell.ancestors().to_list()
    fixed = line.iter().filter(lambda id: is_fixed(Cell.from_id(id))).to_list()
    return nu.And(cell.path().is_null().not_(), fixed.len() == 0)


def move(id: nu.StrArg, into: nu.StrArg, before: nu.StrArg = "") -> nu.Nu:
    """Put the Cell ``id`` into another, or elsewhere in the one it is in. One commit.

    Its name stays when it is free there, else it gets a number, as with
    :func:`~nuspace.page.put`.

    Args:
        id: The Cell, which goes with all inside it.
        into: The Cell it goes in.
        before: The child of ``into`` that comes after it. It comes last with
            ``""``, and also when that one is no longer there.

    Raises:
        Refused: ``into`` is ``id`` or inside it, or one of the two is in no
            space or stays as it is, as :func:`is_fixed` says.
    """
    cell, inside, next_one = Cell.from_id(id), Cell.from_id(into), Cell.from_id(before)

    def check(one: nu.StrArg) -> nu.Nu:
        may = _can_change(Cell.from_id(one))
        return nu.Ensure(may, "nothing moves from or to ", one, exc_cls=Refused)

    is_there = nu.And(next_one.id != cell.id, next_one.parent().fallback("") == inside.id)
    # Out first, so that it is in the way of no name, its own too.
    placed = cell.detach() >> put(nu.List.of(id), into)
    return kv.atomic(check(id) >> check(into) >> placed >> nu.IfDo(is_there, next_one.before(cell)))
