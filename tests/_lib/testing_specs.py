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
from nuspace.page import Page, arrangement, logged, made, membership, on_params, params, viewport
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


class Seen(nu.Shape):
    """What a :class:`Report` keeps of its viewport, and where it is told to go."""

    scrolled = kv.PrimitiveDictRef.slot()
    scroll = kv.PrimitiveDictRef.slot()
    size = kv.PrimitiveDictRef.slot()
    #: ``top``, ``bottom``, ``follow``, ``stay`` or a Block.
    way = kv.StrRef.slot()


class Report(Page, arrangement.Layout, viewport.Scroll, viewport.Screen):
    """Nobody adds or removes anything there. It says where it is on the screen, and goes where it is told."""

    width = "board"
    gutter = False

    @classmethod
    def reactions(cls, ref):
        seen, view = state(Seen), ref.viewport

        def scrolled(said):
            heard = nu.Dict.of(top=said["top"], height=said["height"], max=said["max"])
            keep = seen.scroll.set(view.scroll()) >> seen.scrolled.set(heard)
            return logged(kv.atomic(keep))

        ways = {
            "top": view.to_top(),
            "bottom": view.to_bottom(smooth=True),
            "follow": view.follow(),
            "stay": view.follow("none"),
        }
        go = nu.let(
            lambda to: nu.SwitchDo(to, ways, view.to_block(to)), to=kv.atomic(nu.Str(seen.way))
        )
        return [
            nu.ReactEvery(view.on_scrolled(), scrolled),
            nu.ReactEvery(
                view.on_resized(), lambda _: logged(kv.atomic(seen.size.set(view.size())))
            ),
            nu.ReactEvery(kv.atomic(seen.way.on_change()), lambda _: logged(go)),
        ]


class Log(Page, arrangement.Layout, membership.Remove, viewport.Follow):
    """It stays at its end, and nobody adds to it by hand."""

    width = "full"
    frame = "bare"


class LongLog(Log, viewport.Virtualize):
    """One for very many Blocks."""


def new_page(name):
    """The body of the Recipe of a kind of Page."""

    def new():
        return made(name, cls=["page", "mp-proc"], spec=f"testing.{name}", version="1")

    return new


def two():
    """Two Blocks at once."""

    def one(text):
        return made("two", cls=["block"], spec="testing.says", version="1", args=text)

    def both(first, second):
        return nu.List(first) + nu.List(second)

    return nu.let(both, first=one("args = {'text': 'one'}"), second=one("args = {'text': 'two'}"))


def broken():
    return nu.raise_(KeyError, "out of flour")


PAGES = {
    "notes": Notes,
    "failing": Failing,
    "report": Report,
    "log": Log,
    "longlog": LongLog,
}

BODIES = (tab, says, fails, unbuildable, boots, follows, yields, pid, draws, runs)

SPECS = (
    *(Spec(body.__name__, "1", body) for body in BODIES),
    *(kind.spec(name, "1") for name, kind in PAGES.items()),
)

RECIPES = (
    Recipe("two", "Two Blocks.", two),
    Recipe("broken", "It never works.", broken),
    *(Recipe(name, str(kind.__doc__), new_page(name)) for name, kind in PAGES.items()),
)
