"""The layout ops: :func:`get` and :func:`set` around one pure host.

``Web.views[plane].layout`` is internal: nothing reads or writes the raw
slot but :func:`get` and :func:`set`. Code reading a layout calls
:func:`get`::

    import nuspace.web as web

    nu.let(lambda rows: nuspace.atomic(web.layout.get(plane, into=rows)) >> ..., rows=[])
    nuspace.atomic(web.layout.set(plane, rows))     # or web.set_view(plane, layout=rows)

Both are plain kv terms around :data:`~.model.LayoutReconcile`: two reads (the
slot and the plane's cells), one host call, at most one write. One commit
each, O(that plane).

Safe for a worker to import: it pulls in no server.
"""

from __future__ import annotations

import nu
from nuspace.errors import Refused
from nuspace.ops import plane as plane_ops
from nuspace.shapes.node import CELL
from nuspace.shapes.space import Space
from nuspace.utils.checks import a_plane

from ....shapes import Web
from .model import LayoutReconcile, RowsProblem


__all__ = ["get", "set"]


def _slot(plane: nu.StrArg) -> nu.Nu:
    return Web.views[plane].layout


def _cells(plane: nu.StrArg) -> nu.Nu:
    """The plane's live cell ids, child planes left out: membership, their order means nothing here."""
    kids = plane_ops.children(plane)
    return kids.iter().filter(lambda n: Space.nodes[nu.Str(n)].kind == CELL).to_list()


def get(plane: nu.StrArg, *, into: nu.Ref) -> nu.Nu:
    """The layout, reconciled with the plane's cells, set into ``into``. Heals the slot. Bare term.

    ``let x = LayoutReconcile(slot, cells)``, the slot written only when ``x``
    differs from it, and only on a node that is there (a missing slot reads
    ``[]``). 0 or 1 write. A plane with no cells and no slot reads ``[]``.
    Cost: O(rows + entries).
    """
    slot = _slot(plane)

    def reconciled(held: nu.ObjectRef) -> nu.Nu:
        def heal(x: nu.ObjectRef) -> nu.Nu:
            changed = Space.nodes.contains(plane).and_(nu.List(x) != nu.List(held))
            return nu.IfDo(changed, slot.set(nu.List(x))) >> into.set(nu.List(x))

        return nu.let(heal, x=LayoutReconcile(held, _cells(plane)))

    return nu.let(reconciled, held=slot.fallback([]))


def set(plane: nu.StrArg, rows: nu.ListArg[dict]) -> nu.Nu:
    """Write a plane's layout whole: ``rows`` checked on the shape, then reconciled with its cells. Bare term.

    Reconciled on the way in, so a stale view never writes a broken layout:
    a cell no longer on the plane is dropped, one in two places stays with
    its first holder, one in no row goes last. Last write wins. Cost:
    O(rows + cells).

    Raises:
        Missing: No plane with that id.
        Removed: The plane is removed.
        Refused: A cell, or ``rows`` off the shape (:func:`~.model.rows_problem`).
    """
    checks = a_plane(plane)

    def write(said: nu.ObjectRef) -> nu.Nu:
        shaped = nu.Reject(nu.Str(said) != "", said, exc_cls=Refused)
        return shaped >> _slot(plane).set(nu.List(LayoutReconcile(rows, _cells(plane))))

    return checks >> nu.let(write, said=RowsProblem(rows))
