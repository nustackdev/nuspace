"""The Spec ``tab``: one window. Its cell keeps what is open, so the window comes back with it."""

from __future__ import annotations

import asyncio

import nu
import nustd.kv as kv
import nustd.ui as ui
from nucell.cell import Cell
from nucell.combiners import ancestors_by_class
from nucell.recipe import list_recipes
from nucell.run import Here, rules
from nucell.spec import Spec
from nucell_std.orchestration import restart_child, supervise
from nucell_std.state import state
from nucell_std.state.refs import keys_of
from nuspace.page import logged
from nuspace.page.follow import follow
from nuspace.page.params import Opened
from nuspace.page.places import page_rules
from nuspace.session import SessionPipeRef
from nustd.ws_server import SessionId

from .nav import go
from .refs import Tab
from .sidebar import look, sidebar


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


def _crumb(cell: Cell) -> nu.Dict:
    return nu.Dict.of(id=nu.Str(cell), **look(cell))


def _above(cell: Cell) -> nu.List:
    """The Pages above ``cell``, top first."""
    return nu.List(ancestors_by_class(cell, ["page"]).map(_crumb).to_list()).reversed().to_list()


def _moved(cell: Cell) -> nu.Nu:
    """Tells that ``cell``, or one that is above it now, is moved or changed."""
    trail = nu.List.of(nu.Str(cell)) + cell.ancestors().to_list()

    def one(id: nu.Ref) -> nu.Nu:
        return nu.OnAny(Cell.from_id(id).on_change(), Cell.from_id(id).on_entry_change())

    return nu.OnAnyEach(trail, one)


def tab() -> nu.Nu:
    """The program of a window: it opens what the address says, runs those Pages, and draws around them.

    It needs the window, ``ui.Session``, and a
    :class:`~nuspace.session.SessionPipe` for the Pages to reach it. It never
    ends by itself.
    """
    opened = state(Opened).pages
    pages, change = kv.atomic(keys_of(opened)), kv.atomic(opened.on_children_change())
    run_pages = supervise(cells=pages, change=change, again="never")
    drawn = nu.ParallelAsync(
        nu.Reconcile(Tab.nav.on_change(), logged(go())),
        # The address follows a rename or a move, and says so when the Page is taken out.
        nu.ReconcileLatestEach(
            pages,
            change,
            lambda id: nu.ReactEvery(_moved(Cell.from_id(id)), lambda _: logged(go())),
        ),
        rules(page_rules(SessionPipeRef().address(), SessionId.sid, Here.run), body=run_pages),
        follow(
            pages,
            change,
            lambda run: Tab.pages[run],
            props=lambda cell: {**look(cell), "trail": _above(cell)},
            props_change=_moved,
        ),
        sidebar(),
        nu.ReactEvery(
            Tab.pages.on_page_restart(), lambda asked: logged(restart_child(asked["page"]))
        ),
    )
    shown = (
        ui.boot(Tab.nav, Tab.menu, Tab.sidebar, Tab.solo, Tab.pages)
        >> Tab.menu.show(_Recipes())
        # Before any Page runs, so none starts that the address closes.
        >> logged(go())
        >> drawn
    )
    # A window that has gone is no failure: this is about to be cancelled.
    return nu.TryCatch(shown, errors=ConnectionError, catch=nu.Park())


TAB = Spec("tab", "0.1.0", tab)
