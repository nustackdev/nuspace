"""A branch: the children of one Cell, as many as were asked for."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv as kv
from nucell.cell import Cell
from nucell.store import Store
from nucell_std.state import state

from .look import on_row_change, row
from .runs import last_runs


if TYPE_CHECKING:
    from .refs import CellsRef, RunsRef


__all__ = ["STEP", "Branches", "branch", "first_children", "show_more"]


#: How many children show at first, and how many more each time.
STEP = 100


class Branches(nu.Shape):
    """What a window keeps of its branches, in ``State``."""

    #: By Cell: how many of its children show. Absent for :data:`STEP`.
    limits = kv.DictRef.slot(int)


def first_children(id: nu.StrArg, most: nu.IntArg) -> nu.List[str]:
    """The ids of the first children of ``id``, at most so many. ``children()`` would read those of all."""
    return nu.List(kv.atomic(Store.cell_children[id].ids.keys(limit=most)))


def show_more(id: nu.StrArg) -> nu.Nu:
    """Have the next children of ``id`` show too."""
    limit = state(Branches).limits[id]
    return kv.atomic(limit.set(limit.fallback(STEP) + STEP))


def branch(id: nu.StrArg, cells: CellsRef, runs: RunsRef) -> nu.Nu:
    """Show the first children of ``id`` for as long as this runs, also as they change."""
    limit = state(Branches).limits[id]
    most = nu.Int(limit.fallback(STEP))
    change = nu.OnAny(Cell.from_id(id).on_children_change(), kv.atomic(limit.on_change()))

    def listed(most: nu.Ref) -> nu.Nu:
        # One past them says whether there are more.
        return nu.let(
            lambda ids: cells.show_branch(
                id, nu.List(ids)[: nu.Int(most)], nu.List(ids).len() > most
            ),
            ids=first_children(id, nu.Int(most) + 1),
        )

    def one(child: nu.Ref) -> nu.Nu:
        # Each on its own, so what changes of one is all that is read again. How it
        # ran comes first, so it has its dot as it shows.
        cell = Cell(child)
        return runs.tell(last_runs(nu.List.of(child))) >> nu.Reconcile(
            on_row_change(cell), cells.show_row(child, kv.atomic(row(cell)))
        )

    shown = nu.ParallelAsync(
        nu.Reconcile(change, nu.let(listed, most=kv.atomic(most))),
        nu.ReconcileLatestEach(first_children(id, most), change, one),
    )
    # The window may be gone by then.
    return nu.TryCatch(shown, finally_=nu.TryCatch(cells.drop_branch(id), catch=nu.Noop()))
