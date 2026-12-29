"""The Specs and Recipes of the package ``testing``. ``testing-0.dist-info`` beside this file makes it one."""

from __future__ import annotations

import os

import nu
import nustd.kv as kv
import nustd.ui as ui
from nucell.recipe import Recipe
from nucell.run import Here, rules, run
from nucell.spec import Spec
from nucell_std.orchestration import restart_child, supervise
from nucell_std.state import state
from nucell_std.state.refs import keys_of
from nuspace.page import Opened, PagesRef, follow, made, on_params, page_rules, params
from nuspace.session import SessionPipeRef
from nustd.ws_server import SessionId


class Screen(nu.Shape):
    pages = PagesRef.slot()


def tab():
    """A window with nothing around its Pages, which are the ones in ``Opened``."""
    opened = state(Opened).pages
    cells, change = kv.atomic(keys_of(opened)), kv.atomic(opened.on_children_change())
    return ui.boot(Screen.pages) >> nu.ParallelAsync(
        rules(
            page_rules(SessionPipeRef().address(), SessionId.sid, Here.run),
            body=supervise(cells=cells, change=change, again="never"),
        ),
        follow(cells, change, lambda run: Screen.pages[run]),
        nu.ReactEvery(Screen.pages.on_page_restart(), lambda ev: restart_child(ev["page"])),
    )


@nu.host
def Pid():  # noqa: N802
    return os.getpid()


def says(text):
    """Draws a text and ends."""
    return ui.TextRef("said").set(text)


class Counted(nu.Shape):
    failed = kv.BoolRef.slot()


def fails():
    """Draws, fails the first time, and stays the next."""
    failed = state(Counted).failed
    first = kv.atomic(failed.exists().not_())
    return says("drawn") >> nu.IfDo(
        first, kv.atomic(failed.set(True)) >> nu.raise_(ValueError, "no such column")
    )


def unbuildable():
    raise ValueError("no such column")


def boots():
    """Clears all there is and draws again."""
    first, second = ui.TextRef("first"), ui.TextRef("second")
    return ui.boot(first) >> first.set("a") >> ui.boot(second) >> second.set("b")


def follows():
    """Shows the params of its Page."""
    said = ui.TextRef("said").set(nu.str(params()))
    return nu.Reconcile(on_params(), said)


def yields():
    """Yields a value and draws nothing."""
    return nu.Int(5)


def pid():
    return says(nu.str(Pid())) >> nu.Park()


def draws():
    """Draws its process again and again, and never stops."""
    return nu.ForeverDo(says(nu.str(Pid())))


def runs(cell):
    """Runs another cell, which is none of its Page's."""
    return says("runs") >> nu.TryCatch(run(cell), catch=lambda error: says(nu.str(error)))


def two():
    """Two Blocks at once."""

    def one(text):
        return made("two", cls=["block"], spec="testing.says", version="1", args=text)

    def both(first, second):
        return nu.List(first) + nu.List(second)

    return nu.let(both, first=one("args = {'text': 'one'}"), second=one("args = {'text': 'two'}"))


def broken():
    return nu.raise_(KeyError, "out of flour")


SPECS = tuple(
    Spec(body.__name__, "1", body)
    for body in (tab, says, fails, unbuildable, boots, follows, yields, pid, draws, runs)
)

RECIPES = (Recipe("two", "Two Blocks.", two), Recipe("broken", "It never works.", broken))
