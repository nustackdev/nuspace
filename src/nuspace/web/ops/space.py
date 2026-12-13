"""The core ops SpaceRef runs that take more than one call: a create, a prog write, a batch remove.

Each event of SpaceRef is one core op (:mod:`nuspace.web.drivers.space`);
the ones here are that op with what the browser cannot do itself: find an
installed spec, build a prog for its fabrics before the commit, remove or
restore several entries in one commit. Every other event calls
``nuspace.cell`` straight.

Safe for a worker to import: it pulls in no server.
"""

from __future__ import annotations

import nu
import nuspace
from nu.lang import UNSET, Unset
from nuspace.cell import Cell
from nuspace.ops.brackets import atomic
from nuspace.utils.fabrics import written
from nuspace.utils.placement import anchor_of
from nuspace.utils.tree import parent_of

from ..shapes import CLASS
from .info import store_id
from .specs import installed


__all__ = ["KINDS", "PROGRAM", "create", "remove", "restore", "set_prog"]


#: What a cell made from no CellSpec starts as: a program that runs and draws, not an empty one that fails.
PROGRAM = """\
import nustd
out = nustd.ui.TextRef("out").set("Hello, cell!")
"""

#: What a ``create`` makes.
KINDS = ("plane", "cell")


def create(
    kind: nu.StrArg,
    parent: nu.StrArg,
    spec: nu.StrArg,
    name: nu.StrArg,
    *,
    before: nu.StrArg | Unset = UNSET,
    after: nu.StrArg | Unset = UNSET,
    id_into: nu.Ref,
    name_into: nu.Ref,
) -> nu.Nu:
    """A plane or a cell under ``parent``, from the installed spec ``spec`` names. Brackets itself.

    A plane is always made from a PlaneSpec (the empty plane is a spec of
    nuverse's), named ``name`` (``""``: the install names it). A cell from a
    CellSpec takes its install's name; ``spec`` ``""`` is the starter
    program (:data:`PROGRAM`), given the ``web`` class so the ``.web``
    selector draws it, and named ``name`` (``""``: its id). The spec is
    found and its install built only when this runs
    (:func:`~nuspace.web.ops.specs.installed`): a package installed since
    the tab opened is found. ``id_into`` and ``name_into`` are set to what
    it made. An anchor lands it there in the same commit that makes it:
    no create then move.

    Args:
        kind: ``plane`` or ``cell`` (:data:`KINDS`).
        parent: A plane id, or the browser's id for the top level.
        spec: The installed spec's registered name, ``""`` for a starter cell.
        name: The name wanted, ``""`` for the install's own.
        before: A sibling in ``parent`` to land before. Unset: none.
        after: A sibling in ``parent`` to land after. Unset: none. Neither: the end.
        id_into: Set to the id it made.
        name_into: Set to the name it got.

    Raises:
        Missing: No installed spec of that name.
        ValueError: ``kind`` is neither.
        TypeError: Both ``before`` and ``after``, at build.
    """
    under = store_id(parent)
    anchor_of(before, after)
    anchor = {"before": before} if before is not UNSET else {}
    anchor |= {"after": after} if after is not UNSET else {}
    plane = installed(
        "planes", spec, parent=under, title=name, id_into=id_into, name_into=name_into, **anchor
    )
    install = installed("cells", spec, parent=under, id_into=id_into, name_into=name_into, **anchor)

    def starter(fabrics: nu.ObjectRef) -> nu.Nu:
        # ``""`` names it by its id: the add's own rule.
        return atomic(
            nuspace.cell.add(
                under,
                PROGRAM,
                name=name,
                classes=[CLASS],
                before=before,
                after=after,
                fabrics=nu.Object(fabrics),
                id_into=id_into,
                name_into=name_into,
                skip_validation=True,
            )
        )

    # Builtin: built for its fabrics only, never validated.
    fabrics = written(PROGRAM, scope={"plane": under, "cell": ""}, skip_validation=True)
    cell = nu.IfDo(nu.Str(spec) == "", nu.let(starter, fabrics=fabrics), install)
    bad = nu.Raise("malformed event: a create makes a plane or a cell", exc_cls=ValueError)
    return nu.IfDo(nu.Str(kind) == "plane", plane, nu.IfDo(nu.Str(kind) == "cell", cell, bad))


def set_prog(cell: nu.StrArg, source: nu.StrArg) -> nu.Nu:
    """A node's prog replaced, built and validated first, outside the commit. Brackets itself.

    A source that does not build or validate is saved all the same (the
    tab saves on every keystroke), with no fabric. The slot's live run
    restarts it through its plane's reconcile.
    """

    def on(held: nu.ObjectRef) -> nu.Nu:
        plane = nu.Str(held)

        def write(fabrics: nu.ObjectRef) -> nu.Nu:
            return atomic(
                nuspace.cell.set_prog(
                    cell, source, fabrics=nu.Object(fabrics), skip_validation=True
                )
            )

        return nu.let(write, fabrics=written(source, scope={"plane": plane, "cell": cell}))

    return nu.let(on, held=atomic(parent_of(cell)))


def remove(ids: nu.ListArg[str], parent: nu.StrArg) -> nu.Nu:
    """Every one of ``ids`` removed from ``parent``, in one commit: if one cannot go, none does. Bare.

    Raises:
        Missing: One is not in ``parent``.
        Removed: One is removed already.
        Refused: One is a system plane.
    """
    under = store_id(parent)
    return nu.ForEachDo(ids, lambda c: nuspace.cell.remove(Cell.from_entry(under, nu.Str(c))))


def restore(ids: nu.ListArg[str], parent: nu.StrArg) -> nu.Nu:
    """Every one of ``ids`` back in ``parent`` where it was, in one commit: a delete's Undo. Bare.

    Raises:
        Missing: One has no entry in ``parent``.
        Refused: One is not removed, or went with a plane removed above it.
    """
    under = store_id(parent)
    return nu.ForEachDo(ids, lambda c: nuspace.cell.restore(Cell.from_entry(under, nu.Str(c))))
