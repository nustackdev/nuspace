"""``nuspace.plane``: the container ops. A plane is a cell that holds others.

Only what is about containment lives here: :func:`add` (a child plane, prog
mandatory), :func:`children` (its live children in order),
:func:`on_change` and :func:`on_children_change` (watches). Everything
that works on any cell, a plane included (move, transfer, rename, remove,
restore, set_prog, set_meta, set_icon, set_classes, exists, title), is
``nuspace.cell``. The root plane is ``/``, id ``"root"``.

Every op is a bare term: the caller brackets it, ``nuspace.atomic(...)`` in
code without flows, ``nuspace.bracketed`` in flows. Programs write the
module in front: ``nuspace.plane.add(...)``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Literal

from nuspace.places import Cell
from nuspace.shapes.node import PLANE

from . import node
from .node import children, on_change, on_children_change


if TYPE_CHECKING:
    import nu
    from nuspace.specs.specs import PlaneSpec


__all__ = ["add", "children", "on_change", "on_children_change"]


def add(
    parent: nu.StrArg | Cell,
    prog: nu.StrArg | None = None,
    *,
    spec: PlaneSpec | str | None = None,
    id: nu.StrArg | None = None,
    name: nu.StrArg | None = None,
    before: nu.StrArg | None = None,
    after: nu.StrArg | None = None,
    icon: nu.StrArg = "",
    classes: tuple[str, ...] | list[str] | nu.Nu = (),
    system: nu.BoolArg = False,
    meta: dict[str, Any] | nu.Nu | None = None,
    into: nu.Ref | None = None,
    origin: Literal["", "spec", "system"] = "",
) -> nu.Nu:
    """Create a plane, with no children, in ``parent``. Create only: an id taken raises.

    One commit: the node (its prog, the fabrics worked out from it, its
    empty entry list), its entry in ``parent`` under its name, the parent's
    ``modified_at`` stamped and ``version`` +1. Told to telemetry. Cost:
    O(depth), about 25 keys.

    ``spec=`` makes it from a :class:`~nuspace.specs.PlaneSpec` (or its
    registered name) instead: its prog, its cells and child planes, a tree
    in one Space commit, then its web row. That form brackets itself (see
    :mod:`nuspace.specs.ops`): run it on its own.

    Args:
        parent: The plane it goes in, an id or a cell.
        prog: Its program over its children. Mandatory, no default, unless
            ``spec`` is given.
        spec: The spec to make it from, or its registered name.
        id: Its id, key chars. Minted when the op evaluates when absent.
        name: Its name in ``parent``, unique among its live entries.
            Absent: a generated one (``happy-pink-zebra``); from a spec, the
            spec's label when free.
        before: A child of ``parent`` to place it before.
        after: A child of ``parent`` to place it after. Neither: the end.
        icon: ``lucide:<name>`` or ``emoji:<char>``. ``""``: a default.
        classes: What it is, the tags rules match on.
        system: Protected: remove and transfer refuse it.
        meta: The free dict, for programs. nuspace never reads it.
        into: A ref set to the id once made, for a minted one.
        origin: What made it, for telemetry only: ``system`` for an install
            tree, ``spec`` for a spec's planes. ``""``: by hand.

    Raises:
        Exists: The id is taken, or the name in ``parent``.
        Missing: No parent or anchor with that id; no spec of that name, at build.
        Removed: The parent or the anchor is removed.
        Refused: The parent is a cell, an anchor elsewhere, an id that is
            not key chars, a name or an icon spelled wrong (a literal at build).
        TypeError: Both ``before`` and ``after``; neither ``prog`` nor
            ``spec``, or both; at build.
    """
    container = parent.id if isinstance(parent, Cell) else parent
    if (prog is None) == (spec is None):
        msg = "plane.add takes a prog or a spec=, exactly one: a plane's prog is mandatory"
        raise TypeError(msg)
    if spec is not None:
        from nuspace.specs.ops import add_plane  # the spec ops read this module

        return add_plane(
            spec,
            id,
            parent=container,
            before=before,
            after=after,
            name=name,
            into=into,
            origin=origin,
        )
    return node.add(
        PLANE,
        container,
        prog,
        id=id,
        name=name,
        before=before,
        after=after,
        icon=icon,
        classes=classes,
        system=system,
        meta=meta,
        into=into,
        origin=origin,
    )
