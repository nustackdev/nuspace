"""The sidebar of a window: the Pages as far as they are unfolded, folding, and adding one."""

from __future__ import annotations

import nu
import nustd.kv as kv
from nucell.cell import Cell, Cells
from nucell.combiners import children_by_class
from nucell.store import ROOT
from nucell_std.state import state
from nuspace.page import add, logged

from .refs import Tab
from .shapes import TabState


__all__ = ["look", "sidebar"]


def look(cell: Cell) -> dict[str, nu.Nu]:
    """How a Page looks where it is listed."""
    return {"name": cell.name.fallback(""), "icon": cell.attributes.get_item("icon", "")}


def _branch(id: nu.Ref) -> nu.Nu:
    """Show the Pages directly in ``id`` for as long as this runs."""
    cell, side = Cell.from_id(id), Tab.sidebar
    pages = children_by_class(cell, ["page"])

    def shown(ids: nu.Ref) -> nu.Nu:
        looks = nu.List(ids).iter().map(lambda id: nu.Tuple.of(id, _look(id))).to_list()
        looks_change = nu.OnAnyEach(nu.List(ids), lambda id: Cell.from_id(id).on_change())
        return nu.Reconcile(looks_change, side.show_branch(id, kv.atomic(looks)))

    # Also when a child becomes a Page or stops being one, which its parent isn't told of.
    change = nu.OnAny(cell.on_children_change(), Cells.on_by_class_change("page"))
    live = nu.ReconcileLatest(nu.tuple(pages.to_list()), change, shown)
    # The window may be gone by then.
    return nu.TryCatch(live, finally_=nu.TryCatch(side.drop_branch(id), catch=nu.Noop()))


def _look(id: nu.Ref) -> nu.Dict:
    return nu.Dict.of(**look(Cell.from_id(id)))


def sidebar() -> nu.Nu:
    """Keep the sidebar as the space is, and do what is asked there. It never ends by itself."""
    side, unfolded = Tab.sidebar, state(TabState).unfolded
    held, change = nu.List(unfolded.fallback([])), kv.atomic(unfolded.on_change())

    def fold(asked: nu.ObjectRef) -> nu.Nu:
        page = nu.Str(asked["page"])
        others = held.iter().filter(lambda id: nu.Str(id) != page).to_list()
        written = unfolded.set(nu.If(asked["open"], others + nu.List.of(page), others))
        there = nu.Or(nu.Not(asked["open"]), Cell.from_id(page).exists())
        return logged(kv.atomic(nu.IfDo(there, written)))

    def new(asked: nu.ObjectRef) -> nu.Nu:
        token = asked["token"]
        return nu.TryCatch(
            nu.let(
                lambda ids: side.added(token, page=nu.List(ids).first_elem()),
                ids=add(asked["recipe"], asked["parent"]),
            ),
            catch=lambda error: side.added(token, error=nu.str(error)),
        )

    return nu.ParallelAsync(
        # Listens before it shows anything to click on.
        nu.ReactEvery(side.on_fold(), fold),
        nu.ReactEvery(side.on_add(), new),
        nu.ReconcileLatestEach(kv.atomic(nu.List.of(ROOT) + held), change, _branch),
        nu.Reconcile(change, side.show_unfolded(kv.atomic(held))),
    )
