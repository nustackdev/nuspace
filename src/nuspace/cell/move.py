"""Moving a Cell somewhere else in the space."""

from __future__ import annotations

import nu
import nustd.kv as kv
from nucell.cell import Cell
from nucell.errors import Refused
from nuspace.page import put


__all__ = ["move"]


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
        Refused: ``into`` is ``id`` or inside it, or one of the two isn't in the space.
    """
    cell, inside, next_one = Cell.from_id(id), Cell.from_id(into), Cell.from_id(before)

    def check(one: nu.StrArg) -> nu.Nu:
        gone = Cell.from_id(one).path().is_null()
        return nu.Reject(gone, "cell ", one, " is not in the space", exc_cls=Refused)

    is_there = nu.And(next_one.id != cell.id, next_one.parent().fallback("") == inside.id)
    placed = put(nu.List.of(id), into) >> nu.IfDo(is_there, next_one.before(cell))
    return kv.atomic(check(id) >> check(into) >> placed)
