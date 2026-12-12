"""The layout ops: :func:`get` and :func:`set` around one pure host.

``Web.views[plane].layout`` is internal: nothing reads or writes the raw
slot but :func:`get` and :func:`set`. Code reading a layout calls
:func:`get`::

    import nuspace.web as web

    nu.let(lambda got: nuspace.atomic(web.layout.get(plane, into=got)) >> ..., got={})
    nuspace.atomic(web.layout.set(plane, {"body": rows, "left": [...]}))
    nuspace.atomic(web.layout.set(plane, rows))     # a plain list: body
    nuspace.atomic(web.set_view(plane, layout=...))  # the same, through the view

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

from ...shapes import Web
from .model import AREAS, LayoutProblem, LayoutReconcile


__all__ = ["get", "set"]


#: What a missing slot reads: every area empty, what a plane with no cells reconciles to.
EMPTY = {area: [] for area in AREAS}


def _slot(plane: nu.StrArg) -> nu.Nu:
    return Web.views[plane].layout


def _store(plane: nu.StrArg, held: nu.Nu, x: nu.Nu) -> nu.Nu:
    """Write ``x`` (areas) to the slot holding ``held``.

    An older slot holds a list: the store keeps a list and a dict as
    containers of their own kind, and will not turn one into the other in
    place, so that slot is erased first. Every later write is dict on dict.
    """
    slot = _slot(plane)
    return nu.IfDo(nu.IsInstance(held, list), slot.erase()) >> slot.set(nu.Dict(x))


def _cells(plane: nu.StrArg) -> nu.Nu:
    """The plane's live cell ids, child planes left out: membership, their order means nothing here."""
    kids = plane_ops.children(plane)
    return kids.iter().filter(lambda n: Space.nodes[nu.Str(n)].kind == CELL).to_list()


def get(plane: nu.StrArg, *, into: nu.Ref) -> nu.Nu:
    """The layout, every area, reconciled with the plane's cells, set into ``into``. Heals the slot. Bare term.

    ``let x = LayoutReconcile(slot, cells)``, the slot written only when ``x``
    differs from it, and only on a node that is there (a missing slot reads
    every area empty). 0 or 1 write. An older slot holding a plain list of
    rows reads as body, and the first get writes it back as areas. A plane
    with no cells and no slot reads every area empty, and writes nothing.
    Cost: O(rows + entries).
    """
    slot = _slot(plane)

    def reconciled(held: nu.ObjectRef) -> nu.Nu:
        def heal(x: nu.ObjectRef) -> nu.Nu:
            changed = Space.nodes.contains(plane).and_(nu.Object(x) != nu.Object(held))
            return nu.IfDo(changed, _store(plane, held, x)) >> into.set(nu.Dict(x))

        return nu.let(heal, x=LayoutReconcile(held, _cells(plane)))

    return nu.let(reconciled, held=slot.fallback(EMPTY))


def set(plane: nu.StrArg, layout: nu.DictArg[str, list] | nu.ListArg[dict]) -> nu.Nu:
    """Write a plane's layout whole: ``layout`` checked on the shape, then reconciled with its cells. Bare term.

    ``layout`` is a dict of areas (any of ``top``, ``left``, ``body``,
    ``right``, ``bottom``; one left out is empty), or a plain list of rows,
    read as body: code and agents writing the older shape keep working.
    Reconciled on the way in, so a stale view never writes a broken layout:
    a cell no longer on the plane is dropped, one in two places stays with
    the first in reading order, one in no area goes last in body. Stored
    with every area. Last write wins. Cost: O(rows + cells).

    Raises:
        Missing: No plane with that id.
        Removed: The plane is removed.
        Refused: A cell, or ``layout`` off the shape (:func:`~.model.layout_problem`).
    """
    checks = a_plane(plane)

    def write(said: nu.ObjectRef, held: nu.ObjectRef) -> nu.Nu:
        shaped = nu.Reject(nu.Str(said) != "", said, exc_cls=Refused)
        return shaped >> _store(plane, held, LayoutReconcile(layout, _cells(plane)))

    return checks >> nu.let(write, said=LayoutProblem(layout), held=_slot(plane).fallback(EMPTY))
