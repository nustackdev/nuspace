"""``add``: make a cell, set it up and attach it, in one."""

from __future__ import annotations

import nu
import nustd.kv as kv
from nu.lang import UNSET, Unset
from nuspace.cell.walk import known
from nuspace.store import Space, new_id, new_node

from .content import fill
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
    spec: nu.StrArg | Unset = UNSET,
    version: nu.StrArg | Unset = UNSET,
    args: nu.StrArg | Unset = UNSET,
    into: nu.Ref | Unset = UNSET,
) -> nu.Nu:
    """Make a cell, set it up and attach it, in one commit.

    Args:
        parent: The cell to put it under.
        name: Its name.
        cls: As in :func:`~nuspace.cell.ops.edit`.
        attributes: As in :func:`~nuspace.cell.ops.edit`.
        first: As in :func:`~nuspace.cell.ops.attach`.
        before: As in :func:`~nuspace.cell.ops.attach`.
        after: As in :func:`~nuspace.cell.ops.attach`.
        spec: As in :func:`~nuspace.cell.ops.set_content`. Without it the cell has no content.
        version: As in :func:`~nuspace.cell.ops.set_content`. Needed with ``spec``.
        args: As in :func:`~nuspace.cell.ops.set_content`.
        into: A ref set to the new id.

    Raises:
        Missing: No such parent or sibling.
        Exists: A child of ``parent`` has the name.
        Refused: As ``edit``, ``attach`` and ``set_content``.
        TypeError: More than one place is given, a spec without a version, or
            a version or args without a spec, at build.
    """
    if (spec is UNSET) != (version is UNSET) or (spec is UNSET and args is not UNSET):
        msg = "a content is a spec and a version, and args only with them"
        raise TypeError(msg)
    marks, where = given(classes=cls, attributes=attributes), place(first, before, after)
    content = given(spec=spec, version=version, args=args)
    if content and args is UNSET:
        content |= given(args="")
    cell = Args.cell
    added = (
        new_node(cell)
        >> Space.nodes[cell].name.set(Slug(Args.name))
        >> mark(cell, marks)
        >> enter(cell, Args.parent, where)
    )
    if content:
        added = added >> fill(cell)
    if into is not UNSET:
        added = added >> into.set(cell)
    values = {"parent": known(parent), **given(name=name), **marks, **where, **content}
    return kv.atomic(nu.let(Args, added, cell=new_id(), **values))
