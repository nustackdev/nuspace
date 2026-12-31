"""The Spec ``tab``: one window. Its Cell keeps what is open, so the window comes back with it."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import nu
import nustd.kv as kv
import nustd.ui as ui
from nucell.recipe import list_recipes
from nucell.run import Here, rules
from nucell.spec import Spec
from nucell.store import ROOT
from nucell_std.orchestration import restart_child, supervise
from nucell_std.state import state
from nucell_std.state.refs import keys_of
from nuspace.cell import (
    branch,
    follow_looks,
    follow_runs,
    list_pages,
    look,
    show,
    show_more,
    trail,
)
from nuspace.page import logged
from nuspace.page.follow import follow
from nuspace.page.params import Opened
from nuspace.page.places import page_rules
from nuspace.session import SessionPipeRef
from nustd.ws_server import SessionId

from .desks import desks
from .opening import opening
from .refs import Tab
from .shapes import TabState
from .sidebar import sidebar


if TYPE_CHECKING:
    from nucell.recipe import Recipe


__all__ = ["TAB", "tab"]


#: What the menus read of a Recipe, beside its id and what it is about.
_ATTRIBUTES = ("title", "icon", "writes")

#: The tags that put a Recipe in a menu: ``+`` in the sidebar, or ``/`` on a Page.
_MENUS = {"page", "block"}


def _tags(recipe: Recipe) -> list[str]:
    """Its tags. One with neither of a menu has that of its attribute ``menu``, as was said before there were tags."""
    if _MENUS.isdisjoint(recipe.tags) and "menu" in recipe.attributes:
        return [*recipe.tags, str(recipe.attributes["menu"])]
    return list(recipe.tags)


def _offered() -> list[dict[str, object]]:
    return [
        {"id": id, "about": recipe.about, "tags": tags}
        | {name: str(recipe.attributes.get(name, "")) for name in _ATTRIBUTES}
        for id, recipe in list_recipes().items()
        if not _MENUS.isdisjoint(tags := _tags(recipe))
    ]


@nu.host
async def _Recipes() -> list[dict[str, object]]:  # noqa: N802
    """The Recipes that are in a menu."""
    # On a thread, as it imports packages, and all windows are on this loop.
    return await asyncio.to_thread(_offered)


def tab() -> nu.Nu:
    """The program of a window: it opens what the browser says it shows, runs the Pages of it, and draws around them.

    It needs the window, ``ui.Session``, and a
    :class:`~nuspace.session.SessionPipe` for the Pages to reach it. It never
    ends by itself.
    """
    kept, opened = state(TabState), state(Opened)
    pages, change = kv.atomic(keys_of(opened.pages)), kv.atomic(opened.pages.on_children_change())
    cells, cells_change = opened.cells.fallback([]), kv.atomic(opened.cells.on_change())
    branches = nu.List.of(ROOT) + kept.unfolded.fallback([]) + cells
    unfolded = kv.atomic(kept.unfolded.on_change())
    run_pages = supervise(cells=pages, change=change, again="never")
    shown = nu.ParallelAsync(
        rules(page_rules(SessionPipeRef().address(), SessionId.sid, Here.run), body=run_pages),
        nu.ReconcileLatestEach(
            kv.atomic(cells), cells_change, lambda id: show(id, Tab.cells, Tab.runs)
        ),
    )
    drawn = nu.ParallelAsync(
        # What was open before may be closed by the first list, so nothing of it begins until then.
        nu.ReactOnce(cells_change, shown),
        opening(),
        follow(
            pages,
            change,
            lambda run: Tab.pages[run],
            props=lambda cell: {**look(cell), "trail": trail(cell)},
            props_follow=lambda cell, body, change: follow_looks(nu.List.of(cell), body, change),
        ),
        sidebar(),
        desks(),
        nu.ReactEvery(Tab.cells.on_more(), lambda asked: logged(show_more(asked["cell"]))),
        nu.ReactEvery(
            Tab.cells.on_list_pages(),
            lambda asked: logged(
                list_pages(Tab.cells, asked["token"], asked["cell"], asked["after"])
            ),
        ),
        # In the sidebar and of what is open, once for both.
        nu.ReconcileLatestEach(
            kv.atomic(branches),
            nu.OnAny(unfolded, cells_change),
            lambda id: branch(id, Tab.cells, Tab.runs),
        ),
        nu.ReactEvery(
            Tab.pages.on_page_restart(), lambda asked: logged(restart_child(asked["page"]))
        ),
    )
    booted = (
        ui.boot(Tab.viewers, Tab.desks, Tab.menu, Tab.sidebar, Tab.cells, Tab.runs, Tab.pages)
        >> Tab.menu.show(_Recipes())
        >> follow_runs(Tab.runs, drawn)
    )
    # A window that has gone is no failure: this is about to be cancelled.
    return nu.TryCatch(booted, errors=ConnectionError, catch=nu.Park())


TAB = Spec("tab", "0.1.0", tab)
