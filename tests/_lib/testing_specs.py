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
from nuspace.page import Page, arrangement, made, membership, on_params, params
from nuspace.page.blocks import blocks, on_blocks_change
from nuspace.page.follow import follow
from nuspace.page.params import Opened
from nuspace.page.places import page_rules
from nuspace.page.refs import PagesRef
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


class Noted(nu.Shape):
    count = kv.IntRef.slot()
    tries = kv.IntRef.slot()


class Notes(Page, arrangement.Layout, membership.Add):
    """A kind of its own: nothing is removed there, and it keeps how many Blocks it has."""

    @classmethod
    def reactions(cls, ref):
        count = kv.atomic(state(Noted).count.set(blocks().count()))
        return [nu.Reconcile(on_blocks_change(), count)]


class Failing(Notes):
    """One part of it fails for good, one only the first time, and one ends."""

    @classmethod
    def reactions(cls, ref):
        tries, failed = state(Noted).tries, state(Counted).failed
        tried = kv.atomic(tries.set(tries.fallback(0) + 1))
        first = kv.atomic(failed.exists().not_())
        fails = kv.atomic(failed.set(True)) >> nu.raise_(ValueError, "not yet")
        return [
            tried >> nu.raise_(ConnectionRefusedError, "nobody there"),
            nu.IfDo(first, fails, ref.membership.added("", error="it works now")),
            nu.Noop(),
        ]


def new_notes():
    return made("notes", cls=["page", "mp-proc"], spec="testing.notes", version="1")


def new_failing():
    return made("failing", cls=["page", "mp-proc"], spec="testing.failing", version="1")


def two():
    """Two Blocks at once."""

    def one(text):
        return made("two", cls=["block"], spec="testing.says", version="1", args=text)

    def both(first, second):
        return nu.List(first) + nu.List(second)

    return nu.let(both, first=one("args = {'text': 'one'}"), second=one("args = {'text': 'two'}"))


def broken():
    return nu.raise_(KeyError, "out of flour")


BODIES = (tab, says, fails, unbuildable, boots, follows, yields, pid, draws, runs)

SPECS = (
    *(Spec(body.__name__, "1", body) for body in BODIES),
    Notes.spec("notes", "1"),
    Failing.spec("failing", "1"),
)

RECIPES = (
    Recipe("two", "Two Blocks.", two),
    Recipe("broken", "It never works.", broken),
    Recipe("notes", "A Page of its own kind.", new_notes),
    Recipe("failing", "A Page with parts that fail.", new_failing),
)
