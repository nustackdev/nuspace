"""The desks: Cells that somebody put together, kept once for the space.

``/web`` keeps them, so all windows have the same. A window changes them at
once by itself and then says so. What it can't have, as another one was
quicker, it is told as it is.
"""

from __future__ import annotations

import nu
import nustd.kv as kv
from nucell.cell import Cell, Cells
from nucell_std.state import state
from nucell_std.state.refs import keys_of
from nuspace.cell import follow_looks
from nuspace.cell.look import row
from nuspace.cell.runs import last_runs
from nuspace.page import logged

from .items import CellsOf, Entries, Items
from .refs import Tab


__all__ = ["Desk", "Desks", "add_favorites", "desks"]


class Desk(nu.Shape):
    """One desk."""

    name = kv.StrRef.slot()
    #: Its items by their id, from top to bottom, see :mod:`.items`. Each is written whole.
    entries = kv.OrderedDictRef.slot(kv.PrimitiveDictRef)


class Desks(nu.Shape):
    """What ``/web`` keeps of the desks, in ``State``."""

    #: By id, in the order of the sidebar.
    desks = kv.OrderedDictRef.slot(Desk)


def _kept() -> kv.OrderedDictRef:
    return state(Desks, Cell.from_path("/web")).desks


def _new(id: nu.StrArg, name: nu.StrArg, items: nu.DictArg[str, dict]) -> nu.Nu:
    # Each field by itself: a dict for all of it would leave the items where no read of them looks.
    desk = _kept()[id]
    return desk.name.set(name) >> desk.entries.set(items)


def add_favorites() -> nu.Nu:
    """The first desk of a space, empty. Once: a space whose desks are all deleted still has a place for them."""
    return nu.IfDo(_kept().exists().not_(), _new("favorite", "Favorites", {}))


# --- What a window asks for, each in one commit ---


def _is_there(desk: nu.StrArg) -> nu.Nu:
    return nu.Ensure(keys_of(_kept()).contains(desk), "there is no desk ", desk)


def _to_end(held: kv.OrderedDictRef, id: nu.StrArg) -> nu.Nu:
    return nu.IfDo(held.last("") != id, held.move(id, after=held.last("")))


def _create(asked: nu.ObjectRef) -> nu.Nu:
    id = nu.Str(asked["desk"])
    new = _new(id, nu.Str(asked["name"]), nu.Dict(Entries(asked["items"])))
    free = nu.And(id != "", keys_of(_kept()).contains(id).not_())
    return nu.Ensure(free, "there is a desk already: ", id) >> new


def _rename(asked: nu.ObjectRef) -> nu.Nu:
    id = nu.Str(asked["desk"])
    return _is_there(id) >> _kept()[id].name.set(nu.Str(asked["name"]))


def _move(asked: nu.ObjectRef) -> nu.Nu:
    id, before = nu.Str(asked["desk"]), nu.Str(asked["before"])
    # It comes last too when that one is gone.
    next_one = nu.And(before != id, keys_of(_kept()).contains(before))
    placed = nu.IfDo(next_one, _kept().move(id, before=before), _to_end(_kept(), id))
    return _is_there(id) >> placed


def _write(asked: nu.Ref) -> nu.Nu:
    """The items of one desk. ``order`` has the ids that the window knows, and comes after what it doesn't."""
    desk, order = nu.Dict(asked)["desk"], nu.List(nu.Dict(asked)["order"])
    held = _kept()[desk].entries

    def put(items: nu.Ref) -> nu.Nu:
        there = order.iter().filter(lambda id: keys_of(held).contains(id)).to_list()
        return (
            nu.ForEachDo(nu.Dict(asked)["deletes"], lambda id: held.del_item(id, missing_ok=True))
            >> nu.ForEachDo(
                nu.list(nu.Dict(items).keys()), lambda id: held.set_item(id, nu.Dict(items)[id])
            )
            >> nu.IfDo(keys_of(held) != order, nu.ForEachDo(there, lambda id: _to_end(held, id)))
        )

    return _is_there(desk) >> nu.let(put, items=Entries(nu.Dict(asked)["sets"]))


# --- The program of a window ---


def _show_all() -> nu.Nu:
    ids = kv.atomic(keys_of(_kept()))
    return nu.ForEachDo(ids, _show) >> Tab.desks.show_order(ids)


def _show(id: nu.StrArg) -> nu.Nu:
    desk = _kept()[id]
    # Not of one that is deleted by now.
    read = nu.Dict.of(
        name=desk.name.fallback(""), items=Items(nu.Fallback(desk.entries.extract(), {}))
    )
    return Tab.desks.show_desk(id, kv.atomic(nu.If(keys_of(_kept()).contains(id), read, None)))


def _follow(id: nu.Ref) -> nu.Nu:
    """Show one desk for as long as this runs, also as it changes."""
    shown = nu.Reconcile(kv.atomic(_kept().on_child_change(id)), _show(id))
    # The window may be gone by then.
    return nu.TryCatch(shown, finally_=nu.TryCatch(Tab.desks.show_desk(id, None), catch=nu.Noop()))


def _follow_cells(id: nu.Ref) -> nu.Nu:
    """Say how the Cells on one desk look, for as long as this runs. ``None`` for one that isn't in the space.

    All in one go, and again as one of them changes: a window that opens waits for these too.
    """

    def said(id: nu.Ref) -> nu.Nu:
        cell = Cell.from_id(id)
        return nu.Tuple.of(id, nu.If(cell.path().is_null(), None, row(cell)))

    def follows(cells: nu.Ref) -> nu.Nu:
        ids = nu.List(cells)
        inside = nu.OnAnyEach(
            Cells.of(ids).to_list(), lambda one: Cell.from_id(one).on_children_change()
        )
        rows = nu.dict(kv.atomic(ids.iter().map(said).to_list()))
        return Tab.runs.tell(last_runs(ids)) >> follow_looks(ids, Tab.cells.show_rows(rows), inside)

    cells = CellsOf(kv.atomic(nu.Fallback(_kept()[id].entries.extract(), {})))
    return nu.ReconcileLatest(cells, kv.atomic(_kept().on_child_change(id)), follows)


def desks() -> nu.Nu:
    """Show the desks as they are, and write what this window does with them. It never ends by itself."""
    ref = Tab.desks

    def ask(asked: nu.ObjectRef) -> nu.Nu:
        writes = {
            "desk.create": _create(asked),
            "desk.rename": _rename(asked),
            "desk.move": _move(asked),
            "desk.delete": _kept().del_item(asked["desk"], missing_ok=True),
            "items.write": nu.ForEachDo(asked["writes"], _write),
        }
        # The window has it already, so of what fails it is told how it really is.
        return logged(
            nu.TryCatch(
                kv.atomic(nu.SwitchDo(asked["event"], writes)),
                catch=lambda error: _show_all() >> nu.Raise(error),
            )
        )

    ids = kv.atomic(keys_of(_kept()))
    change = kv.atomic(_kept().on_children_change())
    order_change = nu.OnAny(change, kv.atomic(_kept().on_order_change()))
    # One for all of them, as each may be about what the one before made.
    asks = nu.OnAny(
        ref.on_create(), ref.on_rename(), ref.on_move(), ref.on_delete(), ref.on_write()
    )
    return nu.ParallelAsync(
        # It listens before it shows anything to work on.
        nu.ReactEvery(asks, ask),
        nu.ReconcileLatestEach(ids, change, _follow),
        nu.Reconcile(order_change, ref.show_order(ids)),
        nu.ReconcileLatestEach(ids, change, _follow_cells),
    )
