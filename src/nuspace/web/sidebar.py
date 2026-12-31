"""The sidebar of a window: which Cells are unfolded, adding a Page, and moving a Cell."""

from __future__ import annotations

import nu
import nustd.kv as kv
from nucell.cell import Cell
from nucell_std.state import state
from nuspace.cell import move
from nuspace.page import logged, put
from nuspace.page.recipe import use_asked

from .refs import Tab
from .shapes import TabState


__all__ = ["sidebar"]


def sidebar() -> nu.Nu:
    """Say what is unfolded, and do what is asked there. It never ends by itself."""
    side, unfolded = Tab.sidebar, state(TabState).unfolded
    held = nu.List(unfolded.fallback([]))

    def fold(asked: nu.ObjectRef) -> nu.Nu:
        cell = nu.Str(asked["cell"])
        others = held.iter().filter(lambda id: nu.Str(id) != cell).to_list()
        written = unfolded.set(nu.If(asked["open"], others + nu.List.of(cell), others))
        there = nu.Or(nu.Not(asked["open"]), Cell.from_id(cell).exists())
        return logged(kv.atomic(nu.IfDo(there, written)), side)

    def new(asked: nu.ObjectRef) -> nu.Nu:
        token = asked["token"]
        return nu.TryCatch(
            nu.let(
                lambda ids: (
                    put(ids, asked["parent"]) >> side.added(token, page=nu.List(ids).first_elem())
                ),
                ids=use_asked(asked["recipe"]),
            ),
            catch=lambda error: side.added(token, error=nu.str(error)),
        )

    return nu.ParallelAsync(
        # They listen before it shows anything to click on.
        nu.ReactEvery(side.on_fold(), fold),
        nu.ReactEvery(side.on_add(), new),
        nu.ReactEvery(
            side.on_move(),
            lambda asked: logged(move(asked["cell"], asked["into"], asked["before"]), side),
        ),
        nu.Reconcile(kv.atomic(unfolded.on_change()), side.show_unfolded(kv.atomic(held))),
    )
