"""The Spec ``tab``: one window. Its Cell keeps what is open, so the window comes back with it."""

from __future__ import annotations

import asyncio

import nu
import nustd.kv as kv
import nustd.ui as ui
from nucell.cell import Cell
from nucell.recipe import list_recipes
from nucell.run import Here, rules
from nucell.spec import Spec
from nucell.store import ROOT
from nucell_std.orchestration import restart_child, supervise
from nucell_std.state import state
from nucell_std.state.refs import keys_of
from nuspace.cell import branch, follow_runs, look, on_trail_change, show, show_more, trail
from nuspace.page import logged
from nuspace.page.follow import follow
from nuspace.page.params import Opened
from nuspace.page.places import page_rules
from nuspace.session import SessionPipeRef
from nustd.ws_server import SessionId

from .nav import go
from .refs import Tab
from .shapes import TabState
from .sidebar import sidebar


__all__ = ["TAB", "tab"]


#: What the menus read of a Recipe, beside its id and what it is about.
_ATTRIBUTES = ("title", "icon", "menu", "writes")


def _offered() -> list[dict[str, str]]:
    return [
        {"id": id, "about": recipe.about}
        | {name: str(recipe.attributes.get(name, "")) for name in _ATTRIBUTES}
        for id, recipe in list_recipes().items()
        if "menu" in recipe.attributes
    ]


@nu.host
async def _Recipes() -> list[dict[str, str]]:  # noqa: N802
    """The Recipes that are in a menu."""
    # On a thread, as it imports packages, and all windows are on this loop.
    return await asyncio.to_thread(_offered)


def tab() -> nu.Nu:
    """The program of a window: it opens what the address says, runs it when it is a Page, and draws around it.

    It needs the window, ``ui.Session``, and a
    :class:`~nuspace.session.SessionPipe` for the Pages to reach it. It never
    ends by itself.
    """
    kept, opened = state(TabState), state(Opened).pages
    pages, change = kv.atomic(keys_of(opened)), kv.atomic(opened.on_children_change())
    fills = nu.If(kept.solo.exists(), nu.List.of(kept.solo), [])
    filled = kv.atomic(kept.solo.on_change())
    # What fills the stage and is no open Page is shown as it is.
    shown = nu.List(fills).iter().filter(lambda id: keys_of(opened).contains(id).not_()).to_list()
    branches = nu.List.of(ROOT) + kept.unfolded.fallback([]) + shown
    unfolded = kv.atomic(kept.unfolded.on_change())
    run_pages = supervise(cells=pages, change=change, again="never")
    drawn = nu.ParallelAsync(
        nu.Reconcile(Tab.nav.on_change(), logged(go())),
        # The address follows a rename or a move, and says so when the Cell is taken out.
        # One that becomes a Page, or stops being one, changes its place.
        nu.ReconcileLatestEach(
            kv.atomic(fills),
            filled,
            lambda id: nu.ReactEvery(on_trail_change(Cell.from_id(id)), lambda _: logged(go())),
        ),
        rules(page_rules(SessionPipeRef().address(), SessionId.sid, Here.run), body=run_pages),
        follow(
            pages,
            change,
            lambda run: Tab.pages[run],
            props=lambda cell: {**look(cell), "trail": trail(cell)},
            props_change=on_trail_change,
        ),
        nu.ReconcileLatestEach(
            kv.atomic(shown), nu.OnAny(filled, change), lambda id: show(id, Tab.cells, Tab.runs)
        ),
        sidebar(),
        nu.ReactEvery(Tab.cells.on_more(), lambda asked: logged(show_more(asked["cell"]))),
        # In the sidebar and on the stage, once for both.
        nu.ReconcileLatestEach(
            kv.atomic(branches),
            nu.OnAny(unfolded, filled, change),
            lambda id: branch(id, Tab.cells, Tab.runs),
        ),
        nu.ReactEvery(
            Tab.pages.on_page_restart(), lambda asked: logged(restart_child(asked["page"]))
        ),
    )
    booted = (
        ui.boot(Tab.nav, Tab.menu, Tab.sidebar, Tab.solo, Tab.cells, Tab.runs, Tab.pages)
        >> Tab.menu.show(_Recipes())
        # Before any Page runs, so none starts that the address closes.
        >> logged(go())
        >> follow_runs(Tab.runs, drawn)
    )
    # A window that has gone is no failure: this is about to be cancelled.
    return nu.TryCatch(booted, errors=ConnectionError, catch=nu.Park())


TAB = Spec("tab", "0.1.0", tab)
