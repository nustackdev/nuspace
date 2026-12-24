"""``add``: make a cell, set it up and attach it, in one."""

from __future__ import annotations

import nu
import nustd.kv as kv
from nu.lang import UNSET, Unset
from nuspace.cell import known
from nuspace.store import Space, new_id, new_node

from .entry import enter, place
from .node import mark
from .rules import Args, Slug, given


__all__ = ["add"]


def add(
    parent: nu.StrArg,
    name: nu.StrArg,
    *,
    cls: nu.ListArg[str] | Unset = UNSET,
    attributes: nu.DictArg[str, nu.StrArg | nu.FloatArg | nu.BoolArg] | Unset = UNSET,
    first: nu.BoolArg | Unset = UNSET,
    before: nu.StrArg | Unset = UNSET,
    after: nu.StrArg | Unset = UNSET,
    into: nu.Ref | Unset = UNSET,
) -> nu.Nu:
    """Make a cell, set it up and attach it, in one commit.

    Args:
        parent: The cell to put it under.
        name: Its name.
        cls: As in :func:`~nuspace.ops.edit`.
        attributes: As in :func:`~nuspace.ops.edit`.
        first: As in :func:`~nuspace.ops.attach`.
        before: As in :func:`~nuspace.ops.attach`.
        after: As in :func:`~nuspace.ops.attach`.
        into: A ref set to the new id.

    Raises:
        Missing: No such parent or sibling.
        Exists: A child of ``parent`` has the name.
        Refused: As ``edit`` and ``attach``.
        TypeError: More than one place is given, at build.
    """
    marks, where = given(classes=cls, attributes=attributes), place(first, before, after)
    cell = Args.cell
    added = (
        new_node(cell)
        >> Space.nodes[cell].name.set(Slug(Args.name))
        >> mark(cell, marks)
        >> enter(cell, Args.parent, where)
    )
    if into is not UNSET:
        added = added >> into.set(cell)
    values = {"parent": known(parent), **given(name=name), **marks, **where}
    return kv.atomic(nu.let(Args, added, cell=new_id(), **values))
