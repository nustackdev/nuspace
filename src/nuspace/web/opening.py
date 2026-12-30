"""``opening``: what a window shows is open, and nothing else.

The browser says what that is: the open list, all of it each time, ``{cell, params}`` for each
Cell. Where on the screen a Cell is has no meaning here.

A Page runs, and any other Cell is shown as it is. That is decided here and only here, again each
time the list, one of its Cells or what is above it changes.
"""

from __future__ import annotations

from urllib.parse import unquote

import nu
import nustd.kv as kv
from nucell.cell import Cell
from nucell.store import ROOT
from nucell_std.state import state
from nucell_std.state.refs import keys_of
from nuspace.cell import STEP, on_trail_change
from nuspace.page import is_page, logged
from nuspace.page.params import Opened

from .refs import Tab
from .shapes import TabState


__all__ = ["opening"]


@nu.host
def _PathOf(address: str) -> str:  # noqa: N802
    """The path of a Cell that an address names, as ``/c/growth/release`` does. ``""`` for ``/``."""
    names = [unquote(name) for name in address.split("/") if name]
    return "/" + "/".join(names[1:]) if names else ""


def _find(address: nu.StrArg) -> nu.Nu:
    """The id of the Cell that an address names, ``""`` for none.

    When none is there, the one this window knew there. ``/`` is the first Page among the first
    Cells of the space.
    """

    def at(path: nu.Ref) -> nu.Nu:
        known = state(TabState).known[path].fallback("")
        # What can't be a path is one that leads nowhere.
        named = nu.TryCatch(
            nu.Str(Cell.from_path(path)).fallback(known), errors=ValueError, catch=nu.Literal("")
        )
        page = Cell.from_id(ROOT).children().take(STEP).filter(is_page).first()
        return nu.If(nu.Str(path) != "", named, page.id.fallback(""))

    return kv.atomic(nu.let(at, path=_PathOf(address)))


def _in_space(id: nu.StrArg) -> nu.Bool:
    return Cell.from_id(id).path().is_null().not_()


def _open(asked: nu.ListArg[dict]) -> nu.Nu:
    """Have these Cells open and no others, each Page with its params. What is so already is not written again."""
    kept, opened = state(TabState), state(Opened)
    pages, cells = opened.pages, opened.cells

    def unfold(id: nu.Ref) -> nu.Nu:
        above = Cell.from_id(id).ancestors().exclude(lambda one: one.id == ROOT).to_list()

        def more(old: nu.Ref) -> nu.Nu:
            new = nu.List(above).iter().filter(lambda id: nu.List(old).contains(id).not_())
            return kept.unfolded.set(nu.List(old) + new.to_list())

        return nu.let(more, old=kept.unfolded.fallback([]))

    def close(run: nu.Ref) -> nu.Nu:
        stays = nu.List(run).iter().map(lambda one: nu.Dict(one)["cell"]).to_list()
        return nu.ForEachDo(
            keys_of(pages), lambda id: nu.IfDo(stays.contains(id).not_(), pages[id].erase())
        )

    def one(asked: nu.Ref, was: nu.Ref) -> nu.Nu:
        id, params = nu.Dict(asked)["cell"], nu.Dict(asked)["params"]
        known = kept.known[Cell.from_id(id).path()]
        had = nu.Object(nu.Fallback(pages[id], None))
        run = nu.IfDo(nu.And(is_page(Cell.from_id(id)), had != params), pages[id].set(params))
        return (
            run
            >> nu.IfDo(known.fallback("") != id, known.set(id))
            # Only on the way in, so what is folded later stays so.
            >> nu.IfDo(nu.List(was).contains(id).not_(), unfold(id))
        )

    def write(there: nu.Ref, was: nu.Ref) -> nu.Nu:
        def runs(one: nu.Ref) -> nu.Bool:
            return is_page(Cell.from_id(nu.Dict(one)["cell"]))

        each = nu.List(there).iter()
        run = each.filter(runs).to_list()
        plain = each.filter(lambda one: nu.Not(runs(one))).map(lambda one: nu.Dict(one)["cell"])
        return (
            nu.let(close, run=run)
            >> nu.ForEachDo(there, lambda asked: one(asked, was))
            # Each time, as the first list of a window is what its Pages wait for.
            >> cells.set(plain.to_list())
        )

    there = nu.List(asked).iter().filter(lambda one: _in_space(nu.Dict(one)["cell"])).to_list()
    return kv.atomic(nu.let(write, there=there, was=keys_of(pages) + cells.fallback([])))


def _keep_open(asked: nu.ListArg[dict]) -> nu.Nu:
    """:func:`_open`, again as one of them is renamed, moved, taken out, or turns into a Page or out of one."""
    ids = nu.List(asked).iter().map(lambda one: nu.Dict(one)["cell"]).to_list()
    cells = nu.List(kv.atomic(ids.iter().filter(lambda id: Cell.from_id(id).exists()).to_list()))
    missing = kv.atomic(ids.iter().filter(lambda id: _in_space(id).not_()).to_list())
    return nu.Reconcile(
        nu.OnAnyEach(cells, lambda id: on_trail_change(Cell.from_id(id))),
        logged(_open(asked) >> Tab.viewers.show_missing(missing)),
    )


def opening() -> nu.Nu:
    """Open what the browser says the window shows, and find what an address names. It never ends by itself."""
    viewers = Tab.viewers

    def answer(asked: nu.ObjectRef) -> nu.Nu:
        address = asked["address"]
        return logged(nu.let(lambda cell: viewers.found(address, cell), cell=_find(address)))

    return nu.ParallelAsync(
        nu.ReactLatest(viewers.on_open(), lambda asked: _keep_open(asked["cells"])),
        nu.ReactEvery(viewers.on_find(), answer),
        # The browser says what it shows once it has this, and by then both listen.
        viewers.show_missing([]),
    )
