"""Changes of a cell itself: ``make``, ``edit``, ``set_attribute`` and ``del_attribute``."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv as kv
from nu.lang import UNSET, Unset
from nuspace.cell.walk import known
from nuspace.errors import Refused
from nuspace.store import Space, new_id, new_node

from .rules import (
    Args,
    AttributeName,
    Attributes,
    AttributeValue,
    Slug,
    Slugs,
    free_name,
    given,
    take_name,
)


if TYPE_CHECKING:
    from collections.abc import Collection

    from nu.lang import NoneArg


__all__ = ["del_attribute", "edit", "make", "mark", "set_attribute"]


def mark(cell: nu.Ref, what: Collection[str]) -> nu.Nu:
    """Set the class and attributes of ``cell``, those of the two that are in ``what``."""
    node, writes = Space.nodes[cell], nu.Noop()
    if "classes" in what:
        writes = writes >> node.cls.set(Slugs(Args.classes))
    if "attributes" in what:
        writes = writes >> node.attributes.set(Attributes(Args.attributes))
    return writes


def _rename(cell: nu.Ref, name: nu.Ref) -> nu.Nu:
    """Give ``cell`` another name, or none when ``name`` is ``None``. The same name writes nothing."""
    node, parents = Space.nodes[cell], Space.indexes.parents
    placed, parent = parents.contains(cell), parents[cell]
    clear = (
        nu.Reject(placed, "cell ", cell, " has a parent and needs a name", exc_cls=Refused)
        >> node.name.erase()
    )
    change = (
        nu.IfDo(placed, free_name(cell, parent))
        >> node.name.set(Slug(name))
        >> nu.IfDo(placed, take_name(cell, parent))
    )
    return nu.IfDo(name != node.name.fallback(None), nu.IfDo(name.is_(None), clear, change))


def make(*, into: nu.Ref | Unset = UNSET) -> nu.Nu:
    """Make a new cell: detached, with no name, class or attributes.

    Args:
        into: A ref set to the new id.

    Raises:
        Exists: No free id was found.
    """
    made = new_node(Args.cell) >> Space.indexes.detached.set_item(Args.cell, True)
    if into is not UNSET:
        made = made >> into.set(Args.cell)
    return kv.atomic(nu.let(Args, made, cell=new_id()))


def edit(
    cell: nu.StrArg,
    *,
    name: nu.StrArg | NoneArg | Unset = UNSET,
    cls: nu.ListArg[str] | Unset = UNSET,
    attributes: nu.DictArg[str, nu.StrArg | nu.FloatArg | nu.BoolArg] | Unset = UNSET,
) -> nu.Nu:
    """Set the name, class or attributes of a cell. What is not given is left alone.

    Args:
        cell: The cell.
        name: The new name. ``None`` clears it, on root or a cell with no parent.
        cls: The whole class, a list of slugs.
        attributes: All attributes: a slug to a str, int, float or bool.

    Raises:
        Missing: No such cell.
        Exists: A sibling has the name.
        Refused: Not a slug, an attribute called id, name or class or with
            another kind of value, or no name on a cell that has a parent.
    """
    args = given(name=name, classes=cls, attributes=attributes)
    changed = mark(Args.cell, args)
    if "name" in args:
        changed = _rename(Args.cell, Args.name) >> changed
    return kv.atomic(nu.let(Args, changed, cell=known(cell), **args))


def set_attribute(
    cell: nu.StrArg, name: nu.StrArg, value: nu.StrArg | nu.FloatArg | nu.BoolArg
) -> nu.Nu:
    """Set one attribute of a cell and leave the others alone.

    Args:
        cell: The cell.
        name: The attribute, a slug.
        value: A str, int, float or bool.

    Raises:
        Missing: No such cell.
        Refused: ``name`` is not a slug, or is id, name or class, or ``value``
            is of another kind.
    """
    attributes = Space.nodes[Args.cell].attributes
    changed = attributes.set_item(AttributeName(Args.name), AttributeValue(Args.value, Args.name))
    return kv.atomic(nu.let(Args, changed, cell=known(cell), **given(name=name, value=value)))


def del_attribute(cell: nu.StrArg, name: nu.StrArg) -> nu.Nu:
    """Remove one attribute of a cell. One it does not have is left as it is.

    Args:
        cell: The cell.
        name: The attribute, a slug.

    Raises:
        Missing: No such cell.
        Refused: ``name`` is not a slug, or is id, name or class.
    """
    attributes = Space.nodes[Args.cell].attributes
    changed = attributes.del_item(AttributeName(Args.name), missing_ok=True)
    return kv.atomic(nu.let(Args, changed, cell=known(cell), **given(name=name)))
