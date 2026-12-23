"""The changes on the tree.

:func:`make`, :func:`attach`, :func:`detach` and :func:`edit`, with
:func:`set_attribute` and :func:`del_attribute` for one attribute alone.
:func:`add` is make, edit and attach in one.

Each is a term with its own ``atomic``: it checks and writes in one commit.
Several inside another ``atomic`` are one commit too. A refused change raises
one of :mod:`nuspace.errors` and nothing is written.

Cells are given by id or as a :class:`~nuspace.cell.Cell`. Arguments are read
once, before anything is written.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import nu
import nustd.kv as kv
from nu.lang import UNSET, Unset
from nuspace.errors import Exists, Missing, Refused
from nuspace.lang.name import NAME_TRIES, generated_name
from nuspace.lang.slug import TAKEN, is_attribute_name, is_slug
from nuspace.ops.given import Given
from nuspace.store import ROOT, Space, new_node


if TYPE_CHECKING:
    from nu.lang import NoneArg


__all__ = ["add", "attach", "del_attribute", "detach", "edit", "make", "set_attribute"]


#: The names attributes can't take, as a refusal lists them.
_TAKEN = ", ".join(TAKEN)

_IsSlug = nu.host(is_slug, name="IsSlug")
_IsAttributeName = nu.host(is_attribute_name, name="IsAttributeName")


@nu.host
def _AreSlugs(value: object) -> bool:  # noqa: N802
    """Whether ``value`` is a list of slugs. A bare string is not."""
    return isinstance(value, (list, tuple)) and all(map(is_slug, value))


@nu.host
def _AreAttributes(value: object) -> bool:  # noqa: N802
    """Whether ``value`` is a dict keyed by attribute names."""
    return isinstance(value, dict) and all(map(is_attribute_name, value))


def _or_none(arg: object) -> object:
    """What a ``let`` holds for ``arg``: ``None`` when it was not given."""
    return None if arg is UNSET else arg


def _if_given(arg: object, ref: nu.Ref) -> nu.Ref | Unset:
    """The ``ref`` that holds ``arg``, to pass on, or ``UNSET`` when it was not given."""
    return UNSET if arg is UNSET else ref


def _known(cell: nu.StrArg) -> nu.Nu:
    """Refuse an id that is no cell."""
    return nu.Ensure(Space.nodes.contains(cell), "no cell ", cell, exc_cls=Missing)


def _not_root(cell: nu.Ref, change: str) -> nu.Nu:
    """Refuse root."""
    return nu.Reject(cell == ROOT, "root can't be ", change, exc_cls=Refused)


def _parent(cell: nu.StrArg) -> nu.Str:
    """The parent of ``cell``, ``""`` when it has none."""
    return Space.indexes.parents.get_item(cell, "")


def _name_free(parent: nu.StrArg, name: nu.StrArg) -> nu.Nu:
    """Refuse a name that a child of ``parent`` has."""
    taken = Space.indexes.by_name[parent].ids.contains(name)
    return nu.Reject(taken, "the name ", name, " is taken in ", parent, exc_cls=Exists)


def _not_inside(parent: nu.StrArg, cell: nu.StrArg) -> nu.Nu:
    """Refuse a ``parent`` that is ``cell`` or below it."""
    top = nu.StepUntil(parent, _parent, lambda at: (at == "").or_(at == cell))
    return nu.Reject(nu.Str(top) == cell, "cell ", parent, " is inside ", cell, exc_cls=Refused)


def _take_out(parent: nu.StrArg, cell: nu.StrArg, name: nu.StrArg) -> nu.Nu:
    """Remove the entry of ``cell`` under ``parent``, and its name there."""
    names = Space.indexes.by_name[parent].ids
    return Space.entries[parent].children.del_item(cell) >> names.del_item(name)


def make(*, into: nu.Ref | Unset = UNSET) -> nu.Nu:
    """Make a new cell: detached, with no name, class or attributes.

    Args:
        into: A ref set to the new id.

    Raises:
        Exists: No free id was found.
    """
    minted = nu.StepUntil(
        generated_name(),
        lambda _: generated_name(),
        lambda id: Space.nodes.contains(id).not_(),
        limit=NAME_TRIES,
        exc_cls=Exists,
        msg="no free id found",
    )

    def body(id: nu.Ref) -> nu.Nu:
        made = new_node(id) >> Space.indexes.detached.set_item(id, True)
        return made if into is UNSET else made >> into.set(id)

    return kv.atomic(nu.let(body, id=minted))


def attach(
    cell: nu.StrArg,
    parent: nu.StrArg,
    *,
    first: nu.BoolArg | Unset = UNSET,
    before: nu.StrArg | Unset = UNSET,
    after: nu.StrArg | Unset = UNSET,
) -> nu.Nu:
    """Put a cell under a parent, last unless told otherwise. A cell that has a parent is moved.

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
        TypeError: More than one position is given, at build.
    """
    if sum(at is not UNSET for at in (first, before, after)) > 1:
        msg = "attach takes one of first=, before= and after="
        raise TypeError(msg)
    anchor = before if before is not UNSET else after

    def body(c: nu.Ref, p: nu.Ref, at_first: nu.Ref, sibling: nu.Ref) -> nu.Nu:
        node, children, indexes = Space.nodes[c], Space.entries[p].children, Space.indexes
        checks = (
            _known(c)
            >> _known(p)
            >> _not_root(c, "attached")
            >> nu.Ensure(node.name.exists(), "cell ", c, " has no name", exc_cls=Refused)
        )
        if anchor is not UNSET:
            other = children.contains(sibling).and_(sibling != c)
            checks = (
                checks
                >> _known(sibling)
                >> nu.Ensure(other, sibling, " is not another child of ", p, exc_cls=Refused)
            )

        if before is not UNSET:
            insert, move = children.insert_before(sibling, c), children.move(c, before=sibling)
        elif after is not UNSET:
            insert, move = children.insert_after(sibling, c), children.move(c, after=sibling)
        else:
            head = children.first(default="")
            insert = nu.IfDo(
                nu.And(at_first, head != ""),
                children.insert_before(head, c),
                children.set_item(c, True),
            )
            move = nu.IfDo(
                at_first,
                children.move(c, before=head),
                children.move(c, after=children.last()),
            )

        def put(old: nu.Ref, name: nu.Ref) -> nu.Nu:
            enter = (
                _name_free(p, name)
                >> _not_inside(p, c)
                >> nu.IfDo(old == "", indexes.detached.del_item(c), _take_out(old, c, name))
                >> insert
                >> indexes.parents.set_item(c, p)
                >> indexes.by_name[p].ids.set_item(name, c)
            )
            # A move among siblings writes no entry, so both watches would miss it.
            # Writing the same values again wakes them.
            reorder = move >> children.set_item(c, True) >> indexes.parents.set_item(c, p)
            return nu.IfDo(old == p, reorder, enter)

        return checks >> nu.let(put, old=_parent(c), name=node.name)

    return kv.atomic(
        nu.let(
            body,
            c=Given(cell),
            p=Given(parent),
            at_first=_or_none(first),
            sibling=Given(_or_none(anchor)),
        )
    )


def detach(cell: nu.StrArg) -> nu.Nu:
    """Take a cell out from under its parent. It keeps its name and its subtree.

    A cell that has no parent is left as it is.

    Raises:
        Missing: No such cell.
        Refused: It is root.
    """

    def body(c: nu.Ref) -> nu.Nu:
        def leave(old: nu.Ref) -> nu.Nu:
            return nu.IfDo(
                old != "",
                _take_out(old, c, Space.nodes[c].name)
                >> Space.indexes.parents.del_item(c)
                >> Space.indexes.detached.set_item(c, True),
            )

        return _known(c) >> _not_root(c, "detached") >> nu.let(leave, old=_parent(c))

    return kv.atomic(nu.let(body, c=Given(cell)))


def _rename(cell: nu.Ref, name: nu.Ref) -> nu.Nu:
    """Give ``cell`` another name, or none when ``name`` is ``None``. The same name writes nothing."""
    node = Space.nodes[cell]

    def body(old: nu.Ref, parent: nu.Ref) -> nu.Nu:
        placed, names = parent != "", Space.indexes.by_name[parent].ids
        clear = (
            nu.Reject(placed, "cell ", cell, " has a parent and needs a name", exc_cls=Refused)
            >> node.name.erase()
        )
        change = (
            nu.Ensure(_IsSlug(name), "the name ", name, " is not a slug", exc_cls=Refused)
            >> nu.IfDo(
                placed,
                _name_free(parent, name) >> names.del_item(old) >> names.set_item(name, cell),
            )
            >> node.name.set(name)
        )
        return nu.IfDo(name != old, nu.IfDo(name.is_(None), clear, change))

    return nu.let(body, old=node.name.fallback(None), parent=_parent(cell))


def edit(
    cell: nu.StrArg,
    *,
    name: nu.StrArg | NoneArg | Unset = UNSET,
    cls: nu.ListArg[str] | Unset = UNSET,
    attributes: nu.DictArg[str, Any] | Unset = UNSET,
) -> nu.Nu:
    """Set the name, class or attributes of a cell. What is not given is left alone.

    Args:
        cell: The cell.
        name: The new name. ``None`` clears it, on root or a cell with no parent.
        cls: The whole class, a list of slugs.
        attributes: All attributes, slug to plain value.

    Raises:
        Missing: No such cell.
        Exists: A sibling has the name.
        Refused: Not a slug, an attribute called id, name or class, or no
            name on a cell that has a parent.
    """

    def body(c: nu.Ref, n: nu.Ref, k: nu.Ref, a: nu.Ref) -> nu.Nu:
        node, checks, writes = Space.nodes[c], _known(c), nu.Noop()
        if name is not UNSET:
            writes = _rename(c, n)
        if cls is not UNSET:
            checks = checks >> nu.Ensure(
                _AreSlugs(k), "the class ", k, " is not a list of slugs", exc_cls=Refused
            )
            writes = writes >> node.cls.set(nu.ToList(k))
        if attributes is not UNSET:
            checks = checks >> nu.Ensure(
                _AreAttributes(a),
                f"attributes are a dict of slugs, none called {_TAKEN}, not ",
                a,
                exc_cls=Refused,
            )
            writes = writes >> node.attributes.set(a)
        return checks >> writes

    return kv.atomic(
        nu.let(
            body,
            c=Given(cell),
            n=_or_none(name),
            k=_or_none(cls),
            a=_or_none(attributes),
        )
    )


def _attribute_name(name: nu.StrArg) -> nu.Nu:
    """Refuse a name no attribute can have."""
    return nu.Ensure(
        _IsAttributeName(name),
        "the attribute ",
        name,
        f" is not a slug, or is called {_TAKEN}",
        exc_cls=Refused,
    )


def set_attribute(cell: nu.StrArg, name: nu.StrArg, value: object) -> nu.Nu:
    """Set one attribute of a cell and leave the others alone.

    Args:
        cell: The cell.
        name: The attribute, a slug.
        value: Its plain value, or a term yielding it.

    Raises:
        Missing: No such cell.
        Refused: ``name`` is not a slug, or is id, name or class.
    """
    return kv.atomic(
        nu.let(
            lambda c, n, v: (
                _known(c) >> _attribute_name(n) >> Space.nodes[c].attributes.set_item(n, v)
            ),
            c=Given(cell),
            n=name,
            v=value,
        )
    )


def del_attribute(cell: nu.StrArg, name: nu.StrArg) -> nu.Nu:
    """Remove one attribute of a cell. One it does not have is left as it is.

    Args:
        cell: The cell.
        name: The attribute, a slug.

    Raises:
        Missing: No such cell.
        Refused: ``name`` is not a slug, or is id, name or class.
    """
    return kv.atomic(
        nu.let(
            lambda c, n: (
                _known(c)
                >> _attribute_name(n)
                >> Space.nodes[c].attributes.del_item(n, missing_ok=True)
            ),
            c=Given(cell),
            n=name,
        )
    )


def add(
    parent: nu.StrArg,
    name: nu.StrArg,
    *,
    cls: nu.ListArg[str] | Unset = UNSET,
    attributes: nu.DictArg[str, Any] | Unset = UNSET,
    first: nu.BoolArg | Unset = UNSET,
    before: nu.StrArg | Unset = UNSET,
    after: nu.StrArg | Unset = UNSET,
    into: nu.Ref | Unset = UNSET,
) -> nu.Nu:
    """Make a cell, set it up and attach it, in one commit.

    Args:
        parent: The cell to put it under.
        name: Its name.
        cls: As in :func:`edit`.
        attributes: As in :func:`edit`.
        first: As in :func:`attach`.
        before: As in :func:`attach`.
        after: As in :func:`attach`.
        into: A ref set to the new id.

    Raises:
        Missing: No such parent or sibling.
        Exists: A child of ``parent`` has the name.
        Refused: As :func:`edit` and :func:`attach`.
        TypeError: More than one position is given, at build.
    """

    def body(
        new: nu.Ref, p: nu.Ref, n: nu.Ref, k: nu.Ref, a: nu.Ref, f: nu.Ref, b: nu.Ref, z: nu.Ref
    ) -> nu.Nu:
        added = (
            make(into=new)
            >> edit(new, name=n, cls=_if_given(cls, k), attributes=_if_given(attributes, a))
            >> attach(
                new,
                p,
                first=_if_given(first, f),
                before=_if_given(before, b),
                after=_if_given(after, z),
            )
        )
        return added if into is UNSET else added >> into.set(new)

    return kv.atomic(
        nu.let(
            body,
            new="",
            p=Given(parent),
            n=name,
            k=_or_none(cls),
            a=_or_none(attributes),
            f=_or_none(first),
            b=Given(_or_none(before)),
            z=Given(_or_none(after)),
        )
    )
