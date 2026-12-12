"""``nuspace.cell``: the generic node ops. They work on any cell, planes included, like ``mv`` on a dir.

A cell is a node with an entry in a plane; a plane is a cell that holds
others. An op on an entry (link, move, transfer, rename, remove, restore,
title, exists) takes a :class:`~nuspace.cell.Cell`, eg
``Cell.from_path("/team/notes")``, and acts on the entry it was reached
through; ``Cell.from_id(id)`` is a node's canonical one. An op on the
node alone (add's plane, set_prog, set_meta, set_icon, set_classes,
clear_state) takes a node id.

Every stamp belongs to its Shape: ``prog_version`` moves only with the prog
(what a run records and reload compares), a node's ``modified_at`` with a
write to its own slots, a plane's ``Children.modified_at`` with a write to
its entries (the one key to watch for a plane's children). Nothing travels
to a parent.

- generic: :func:`move` (reorder in the plane), :func:`transfer` (to
  another plane), :func:`rename`, :func:`remove`, :func:`restore`,
  :func:`set_prog`, :func:`set_meta`, :func:`set_icon`,
  :func:`set_classes`, :func:`exists`, :func:`title`, :func:`clear_state`.
- leaf: :func:`add` (a cell in a plane), :func:`link` (one more plane,
  cells only).

Container ops (adding a plane, a plane's children) are ``nuspace.plane``.
Every op is a bare term the caller brackets (see :mod:`nuspace.ops`).
Programs write the module in front: ``nuspace.cell.add(...)``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from nu.lang import UNSET, Unset
from nuspace.shapes.node import CELL

from . import node
from .node import (
    exists,
    link,
    move,
    remove,
    rename,
    restore,
    set_classes,
    set_icon,
    set_meta,
    set_prog,
    title,
    transfer,
)
from .state import clear_state


if TYPE_CHECKING:
    import nu


__all__ = [
    "add",
    "clear_state",
    "exists",
    "link",
    "move",
    "remove",
    "rename",
    "restore",
    "set_classes",
    "set_icon",
    "set_meta",
    "set_prog",
    "title",
    "transfer",
]


def add(
    plane: nu.StrArg,
    prog: nu.StrArg,
    *,
    spec: nu.StrArg = "",
    name: nu.StrArg | Unset = UNSET,
    before: nu.StrArg | Unset = UNSET,
    after: nu.StrArg | Unset = UNSET,
    classes: nu.ListArg[str] = (),
    meta: nu.DictArg[str, Any] | Unset = UNSET,
    fabrics: nu.ListArg[str] | Unset = UNSET,
    id_into: nu.Ref | Unset = UNSET,
    name_into: nu.Ref | Unset = UNSET,
    origin: nu.StrArg = "",
    skip_validation: nu.BoolArg = False,
) -> nu.Nu:
    """Create a cell in a plane. Its id is minted, a slug (``quiet-breeze-k3XaPq``). Does not run it.

    One commit: the node (its prog, the fabrics worked out from it,
    ``prog_version`` 1, classes, meta), its entry in the plane (before or
    after a sibling, else at the end) under its name, the plane's
    ``Children.modified_at`` stamped. A plane run picks the cell
    up. Told to telemetry. Cost: O(depth), about 20 keys.

    ``spec="<name>"`` records the name of the spec it belongs to
    (``Node.spec``, ``Space.indexes.by_spec``). A cell made from a spec
    goes through the spec's own install.

    Working out the fabrics builds the prog in this process (its module
    code runs), then compiles and validates it: the one check a prog gets,
    runs do not validate. A prog that does not build or validate is stored
    all the same, with no fabric. A caller that brackets more than this op,
    or retries it, works them out first in its own step outside the bracket
    (:func:`~nuspace.utils.fabrics.written`) and passes ``fabrics=`` and
    ``skip_validation=True``, so no build runs inside a commit.

    Args:
        plane: The plane it goes in: its id (``ref.id`` for a Cell).
        prog: Its source.
        spec: The registered name of the spec it belongs to, recorded,
            nothing looked up. ``""``: none.
        name: Its name in the plane, unique among the plane's live entries.
            Absent, or falsy (``""``): its id.
        before: A cell of the plane to place it before.
        after: A cell of the plane to place it after. Neither: the end.
        classes: What it is, the tags selectors match on.
        meta: The free dict, for programs. nuspace never reads it.
        fabrics: The fabrics the prog uses, worked out already, eg a ref
            set from :func:`~nuspace.utils.fabrics.written` with the
            same prog, plane and id. Stored as given. Absent: worked out here.
        id_into: A ref set to its minted id, in the same commit.
        name_into: A ref set to its name, in the same commit.
        origin: What made it, for telemetry only, stored nowhere: ``system``
            for what nuspace seeds itself, ``spec`` for a spec's install.
            ``""``: by hand.
        skip_validation: True, or a term yielding it: no compile, no
            validate, for progs checked already (spec installs, builtin
            code). With ``fabrics`` given as well, the prog is not built.

    Raises:
        Exists: The name is taken in the plane.
        Missing: No plane or anchor with that id.
        Removed: The plane or the anchor is removed.
        Refused: The plane is a cell, an anchor elsewhere, a name spelled wrong.
        TypeError: Classes spelled wrong. Both ``before`` and ``after``, at build.
    """
    return node.add(
        CELL,
        plane,
        prog,
        name=name,
        before=before,
        after=after,
        classes=classes,
        spec=spec,
        meta=meta,
        fabrics=fabrics,
        id_into=id_into,
        name_into=name_into,
        origin=origin,
        skip_validation=skip_validation,
    )
