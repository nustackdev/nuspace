"""Changes of where a cell is: ``attach`` and ``detach``."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv as kv
from nu.lang import UNSET, Unset
from nuspace.cell.walk import known, upwards
from nuspace.errors import Refused
from nuspace.store import ROOT, Space

from .rules import Args, free_name, given, take_name


if TYPE_CHECKING:
    from collections.abc import Collection


__all__ = ["attach", "detach", "enter", "place"]


def place(
    first: nu.BoolArg | Unset, before: nu.StrArg | Unset, after: nu.StrArg | Unset
) -> dict[str, nu.Nu]:
    """Where an entry goes, as values for a ``let``: the one that was given, or none.

    Raises:
        TypeError: More than one is given.
    """
    siblings = {"before": before, "after": after}
    where = given(first=first)
    where |= {side: known(cell) for side, cell in siblings.items() if cell is not UNSET}
    if len(where) > 1:
        msg = f"a cell has one place, not both {' and '.join(where)}"
        raise TypeError(msg)
    return where


def enter(cell: nu.Ref, parent: nu.Ref, where: Collection[str]) -> nu.Nu:
    """Put ``cell``, which has a name and no entry, under ``parent``: last, or as ``where`` says."""
    children = Space.entries[parent].children

    def next_to(sibling: nu.Ref, insert: nu.Nu) -> nu.Nu:
        no_child = (sibling, " is not another child of ", parent)
        return nu.Ensure(children.contains(sibling), *no_child, exc_cls=Refused) >> insert

    put = children.set_item(cell, True)
    if "first" in where:
        head = children.first(default="")
        at_head = nu.And(Args.first, head != "")
        put = nu.IfDo(at_head, children.insert_before(head, cell), put)
    elif "before" in where:
        put = next_to(Args.before, children.insert_before(Args.before, cell))
    elif "after" in where:
        put = next_to(Args.after, children.insert_after(Args.after, cell))
    return take_name(cell, parent) >> put >> Space.indexes.parents.set_item(cell, parent)


def _leave(cell: nu.Ref) -> nu.Nu:
    """Take ``cell`` out from under its parent. The name stays on its node."""
    parents = Space.indexes.parents
    children = Space.entries[parents[cell]].children
    return free_name(cell, parents[cell]) >> children.del_item(cell) >> parents.del_item(cell)


def _not_root(cell: nu.Ref, change: str) -> nu.Nu:
    """Refuse root."""
    return nu.Reject(cell == ROOT, "root can't be ", change, exc_cls=Refused)


def attach(
    cell: nu.StrArg,
    parent: nu.StrArg,
    *,
    first: nu.BoolArg | Unset = UNSET,
    before: nu.StrArg | Unset = UNSET,
    after: nu.StrArg | Unset = UNSET,
) -> nu.Nu:
    """Put a cell under a parent, last unless told otherwise. A cell that has a parent is moved.

    A move among siblings is one too: the cell leaves and enters again, so
    whoever watches it or its parent hears of it.

    Args:
        cell: The cell. Its subtree comes along.
        parent: The cell to put it under. It may be detached itself.
        first: Put it before every other child.
        before: A child of ``parent`` to put it before.
        after: A child of ``parent`` to put it after.

    Raises:
        Missing: No such cell, parent or sibling.
        Exists: A child of ``parent`` has its name.
        Refused: It is root, it has no name, ``parent`` is inside it, or
            ``before`` / ``after`` is not another child of ``parent``.
        TypeError: More than one place is given, at build.
    """
    where = place(first, before, after)
    c, p, indexes = Args.cell, Args.parent, Space.indexes
    inside = upwards(p).contains(c)
    moved = (
        _not_root(c, "attached")
        >> nu.Ensure(Space.nodes[c].name.exists(), "cell ", c, " has no name", exc_cls=Refused)
        >> nu.Reject(inside, "cell ", p, " is inside ", c, exc_cls=Refused)
        >> nu.IfDo(indexes.parents.contains(c), _leave(c), indexes.detached.del_item(c))
        >> enter(c, p, where)
    )
    return kv.atomic(nu.let(Args, moved, cell=known(cell), parent=known(parent), **where))


def detach(cell: nu.StrArg) -> nu.Nu:
    """Take a cell out from under its parent. It keeps its name and its subtree.

    A cell that has no parent is left as it is.

    Raises:
        Missing: No such cell.
        Refused: It is root.
    """
    c, indexes = Args.cell, Space.indexes
    taken_out = _leave(c) >> indexes.detached.set_item(c, True)
    detached = _not_root(c, "detached") >> nu.IfDo(indexes.parents.contains(c), taken_out)
    return kv.atomic(nu.let(Args, detached, cell=known(cell)))
