"""``nuspace.cell``: the generic node ops. They work on any cell, planes included, like ``mv`` on a dir.

A cell is a node with an entry in a plane; a plane is a cell that holds
others. What an op acts on is a :class:`~nuspace.places.Cell` (the chain it
was reached through, eg ``nuspace.at("/team/notes")``) or a node id (its
canonical chain). Ops on an entry act on the entry it was reached through.

Two versions move: ``prog_version`` only with the prog (what a run records
and reload compares), a plane's ``version`` with any write to its entries or
its cells (the one key to watch for a plane's children).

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

from typing import TYPE_CHECKING, Any, Literal

from nuspace.places import Cell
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
    from nuspace.specs.specs import CellSpec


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
    plane: nu.StrArg | Cell,
    prog: nu.StrArg | None = None,
    *,
    spec: CellSpec | str | None = None,
    id: nu.StrArg | None = None,
    name: nu.StrArg | None = None,
    before: nu.StrArg | None = None,
    after: nu.StrArg | None = None,
    classes: tuple[str, ...] | list[str] | nu.Nu = (),
    meta: dict[str, Any] | nu.Nu | None = None,
    fabrics: list[str] | nu.Nu | None = None,
    into: nu.Ref | None = None,
    origin: Literal["", "spec", "system"] = "",
) -> nu.Nu:
    """Create a cell in a plane. Create only: an id taken raises. Does not run it.

    One commit: the node (its prog, the fabrics worked out from it,
    ``prog_version`` 1, classes, meta), its entry in the plane (before or
    after a sibling, else at the end) under its name, the plane's
    ``modified_at`` stamped and ``version`` +1. A plane run picks the cell
    up. Told to telemetry. Cost: O(depth), about 20 keys.

    ``spec=`` without ``prog`` makes it from a
    :class:`~nuspace.specs.CellSpec` (or its registered name): its source,
    classes (plus any ``classes`` given) and short name. ``spec="<name>"``
    with ``prog`` only records the name (``Node.spec``,
    ``Space.indexes.by_spec``).

    Working out the fabrics builds the prog in this process (its module
    code runs). A caller that brackets more than this op, or retries it,
    works them out first in its own step outside the bracket and passes
    ``fabrics=``, so no build runs inside a commit.

    Args:
        plane: The plane it goes in, an id or a cell.
        prog: Its source. Required unless ``spec`` is given.
        spec: The spec to make it from, or its registered name. With
            ``prog``, a name to record, nothing looked up.
        id: Its id, key chars. Minted when the op evaluates when absent.
        name: Its name in the plane, unique among the plane's live entries.
            Absent: a generated one (``happy-pink-zebra``), or the spec's.
        before: A cell of the plane to place it before.
        after: A cell of the plane to place it after. Neither: the end.
        classes: What it is, the tags rules match on. With a spec, added to
            the spec's.
        meta: The free dict, for programs. nuspace never reads it.
        fabrics: The fabrics the prog uses, worked out already, eg a ref
            set from :class:`~nuspace.ops.interactions.Fabrics` with the
            same prog, plane and id. Stored as given. Absent: worked out here.
        into: A ref set to the id in the same commit, for a minted one.
        origin: What made it, for telemetry only, stored nowhere: ``system``
            for what nuspace seeds itself, ``spec`` for a spec plane's
            cells. ``""``: ``spec`` when made from a spec, else by hand.

    Raises:
        Exists: The id is taken, or the name in the plane.
        Missing: No plane or anchor with that id; no spec of that name, at build.
        Removed: The plane or the anchor is removed.
        Refused: The plane is a cell, an anchor elsewhere, an id that is not
            key chars, a name spelled wrong (a literal at build).
        TypeError: Both ``before`` and ``after``; neither ``prog`` nor
            ``spec``; ``prog`` with a spec object; ``classes`` as a term
            with a spec; at build.
    """
    container = plane.id if isinstance(plane, Cell) else plane
    if prog is None and spec is None:
        msg = "cell.add takes a prog or a spec="
        raise TypeError(msg)
    if prog is not None and spec is not None and not isinstance(spec, str):
        msg = "cell.add with a prog takes spec= as a name to record, not a spec"
        raise TypeError(msg)
    if prog is None:
        from nuspace.specs.ops import add_cell  # the spec ops read this module

        if not isinstance(classes, (tuple, list)):
            msg = "cell.add with a spec takes classes as a list, not a term"
            raise TypeError(msg)

        return add_cell(
            container,
            spec,
            id=id,
            name=name,
            before=before,
            after=after,
            classes=classes,
            fabrics=fabrics,
            into=into,
        )
    return node.add(
        CELL,
        container,
        prog,
        id=id,
        name=name,
        before=before,
        after=after,
        classes=classes,
        spec="" if spec is None else spec,
        meta=meta,
        fabrics=fabrics,
        into=into,
        origin=origin,
    )
