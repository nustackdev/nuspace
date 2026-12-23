"""``nuspace.plane``: the container ops. A plane is a cell that holds others.

Only what is about containment lives here: :func:`add` (a child plane, prog
mandatory), :func:`children` (its live children in order, or a window of
them), :func:`child_planes`, :func:`counts`, :func:`has_child` (one child
re-read) and :func:`on_children_change` (a watch naming the child). Everything
that works on any cell, a plane included (move, transfer, rename, remove,
restore, set_prog, set_meta, set_icon, set_classes, exists, title), is
``nuspace.cell``. The root plane is ``/``, id ``"root"``.

Every op is a bare term: the caller brackets it, ``nuspace.atomic(...)`` in
code without flows, ``nuspace.bracketed`` in flows. Programs write the
module in front: ``nuspace.plane.add(...)``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from nu.lang import UNSET, Unset
from nuspace.shapes.node import PLANE

from . import node
from .node import child_planes, children, counts, has_child, on_children_change


if TYPE_CHECKING:
    import nu


__all__ = ["add", "child_planes", "children", "counts", "has_child", "on_children_change"]


def add(
    parent: nu.StrArg,
    prog: nu.StrArg,
    *,
    spec: nu.StrArg = "",
    name: nu.StrArg | Unset = UNSET,
    before: nu.StrArg | Unset = UNSET,
    after: nu.StrArg | Unset = UNSET,
    icon: nu.StrArg = "",
    classes: nu.ListArg[str] = (),
    system: nu.BoolArg = False,
    meta: nu.DictArg[str, Any] | Unset = UNSET,
    id_into: nu.Ref | Unset = UNSET,
    name_into: nu.Ref | Unset = UNSET,
    origin: nu.StrArg = "",
    skip_validation: nu.BoolArg = False,
) -> nu.Nu:
    """Create a plane, with no children, in ``parent``. Its id is minted, a slug (``quiet-breeze-k3XaPq``).

    One commit: the node (its prog, the fabrics worked out from it, its
    empty entry list), its entry in ``parent`` under its name, the parent's
    live plane count plus one. Told to telemetry. Cost:
    O(depth), about 25 keys.

    ``spec="<name>"`` records the name of the spec it belongs to
    (``Node.spec`` and ``Space.indexes.by_spec``, what ``--with`` opens).
    A plane made from a spec goes through the spec's own install.

    Args:
        parent: The plane it goes in: its id (``ref.id`` for a Cell).
        prog: Its program over its children. Mandatory, no default.
        spec: The registered name of the spec it belongs to, recorded,
            nothing looked up. ``""``: none.
        name: Its name in ``parent``, unique among its live entries.
            Absent, or falsy (``""``): its id.
        before: A child of ``parent`` to place it before.
        after: A child of ``parent`` to place it after. Neither: the end.
        icon: ``lucide:<name>``, ``emoji:<char>`` or ``gricon:<seed>``. ``""``: a default.
        classes: What it is, the tags selectors match on.
        system: Protected: remove and transfer refuse it.
        meta: The free dict, for programs. nuspace never reads it.
        id_into: A ref set to its minted id, in the same commit.
        name_into: A ref set to its name, in the same commit.
        origin: What made it, for telemetry only: ``system`` for an install
            tree, ``spec`` for a spec's planes. ``""``: by hand.
        skip_validation: True, or a term yielding it: the prog is built
            for its fabrics only, no compile, no validate, for progs checked
            already (spec installs, builtin code). Otherwise validated here, the one
            check it gets (runs do not validate); a prog that fails it is
            stored all the same, with no fabric.

    Raises:
        Exists: The name is taken in ``parent``.
        Missing: No parent or anchor with that id.
        Removed: The parent or the anchor is removed.
        Refused: The parent is a cell, an anchor elsewhere, a name or an icon
            spelled wrong.
        TypeError: Classes spelled wrong. Both ``before`` and ``after``, at build.
    """
    return node.add(
        PLANE,
        parent,
        prog,
        name=name,
        before=before,
        after=after,
        icon=icon,
        classes=classes,
        system=system,
        spec=spec,
        meta=meta,
        id_into=id_into,
        name_into=name_into,
        origin=origin,
        skip_validation=skip_validation,
    )
