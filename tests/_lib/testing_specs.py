"""The Specs and Recipes of the package ``testing``. ``testing-0.dist-info`` beside this file makes it one."""

from __future__ import annotations

import os

import nu
import nustd.kv as kv
import nustd.ui as ui
from nucell.recipe import Recipe
from nucell.run import Here, rules, run
from nucell.spec import Spec
from nucell_std.orchestration import restart_child, run_all, supervise
from nucell_std.state import state
from nucell_std.state.refs import keys_of
from nuspace.page import (
    Category,
    Page,
    all_blocks,
    arrangement,
    blocks,
    executors,
    logged,
    made,
    membership,
    on_blocks_change,
    on_params,
    params,
    put,
    viewport,
)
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


class Switches(nu.Shape):
    """What a :class:`Switched` is told to let people do, and how to look."""

    arrange = kv.BoolRef.slot()
    add = kv.BoolRef.slot()
    remove = kv.BoolRef.slot()
    width = kv.StrRef.slot()


class Switched(Page, arrangement.Layout):
    """Nothing can be done there, until a program says so while it is open."""

    arrangement_enabled = False

    @classmethod
    def reactions(cls, ref):
        said = state(Switches)
        ways = {
            said.arrange: ref.arrangement.set_enabled,
            said.add: ref.membership.set_add,
            said.remove: ref.membership.set_remove,
            said.width: lambda width: ref.view.set(width, "full", False),
        }

        def follow(slot, tell):
            told = nu.let(lambda now: tell(now), now=kv.atomic(slot.fallback(False)))
            there = kv.atomic(slot.exists())
            return nu.Reconcile(kv.atomic(slot.on_change()), nu.IfDo(there, told))

        return [follow(slot, tell) for slot, tell in ways.items()]


class SwitchedList(Page, arrangement.List, membership.Add, membership.Remove):
    """All can be done there, until a program says so."""

    reactions = vars(Switched)["reactions"]


class Grid(Page, arrangement.Layout, viewport.Screen):
    """One Block to a row, and three from 720 pixels on."""

    @classmethod
    def reactions(cls, ref):
        return [arrangement.reflow(ref, ((0, 1), (720, 3)))]


class Tail(Page, arrangement.List, membership.Add, membership.Remove, viewport.Follow):
    """The last ones, and more of the older ones when asked. Only those run."""

    lazy = True
    window = 3
    page = 2
    executor = executors.web.lazy_list()


class Feed(Page, arrangement.List, membership.Add, membership.Remove):
    """The newest is the first."""

    lazy = True
    newest_first = True
    window = 2
    page = 2
    executor = executors.web.lazy_list()


class Oldest(Page, arrangement.List, membership.Add, membership.Remove):
    """The first ones, and more when asked. All of them run."""

    lazy = True
    window = 2
    page = 2


class Read(nu.Shape):
    """Where somebody is in a :class:`Book`."""

    last = kv.StrRef.slot()


class Book(Page, arrangement.List, membership.Add):
    """It opens where somebody was."""

    lazy = True
    window = 3
    page = 2
    executor = executors.web.lazy_list()

    @classmethod
    def opens_at(cls):
        return kv.atomic(state(Read).last.fallback(""))

    @classmethod
    def reactions(cls, ref):
        changed = kv.atomic(state(Read).last.on_change())
        go = nu.let(lambda at: cls.load_from(at), at=cls.opens_at())
        return [nu.ReactEvery(changed, lambda _: go)]


class LongBook(Book):
    """As long as in earnest."""

    window = 30
    page = 10


class Unread(Tail):
    """It opens at the first one that nobody read."""

    opens_at = vars(Book)["opens_at"]


class LongTail(Tail, viewport.Virtualize):
    """As long as in earnest."""

    window = 30
    page = 10


class LongFeed(Feed):
    """The same the other way round."""

    window = 30
    page = 10


class Backwards(arrangement.Arrangement):
    """It has only what one needs."""

    kind = "list"

    @classmethod
    def show(cls, ref):
        ids, change = blocks(reverse=True).to_list(), all_blocks()[1]
        return nu.Reconcile(change, ref.arrangement.clear() >> ref.arrangement.insert(ids))


class Inbox(Page, Backwards, membership.Add, membership.Remove):
    """The last one is on top."""


class Broken(Category):
    """What it says first fails."""

    category = "gauge"

    @classmethod
    def enable(cls, ref):
        return nu.raise_(ValueError, "the gauge has no needle")


class Gauge(Page, arrangement.List, Broken):
    """The rest of it is fine."""


class Counting(Page, arrangement.List):
    """It says how often something of its own came or went."""

    @classmethod
    def reactions(cls, ref):
        count = state(Noted).count
        more = kv.atomic(count.set(count.fallback(0) + 1))
        return [nu.ReactEvery(on_blocks_change(), lambda _: more)]


class Once(executors.Executor):
    """As the example of ``Executor`` has it."""

    def term(self, page):
        return logged(run_all(cells=blocks().to_list())) >> nu.Park()


class OnceEach(Page, arrangement.List):
    """Each Block runs once."""

    executor = Once()


class Only(Page):
    """It shows nothing, and runs its Blocks."""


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


def rowed():
    """A Page with its first Blocks, side by side."""

    def filled(page, first, second):
        ids = nu.List(first) + nu.List(second)
        columns = [{"blocks": ["one"], "share": 0.7}, {"blocks": ["two"], "share": 0.3}]
        rows = [{"kind": "strip", "columns": columns}]
        by_name = nu.Dict.of(one=ids[0], two=ids[1])
        kept = state(arrangement.LayoutState, page).rows.set(arrangement.Named(rows, by_name))
        return put(ids, page) >> kv.atomic(kept)

    def one(text):
        args = f"args = {{'text': {text!r}}}"
        return made(text, cls=["block"], spec="testing.says", version="1", args=args)

    return made(
        "rowed",
        cls=["page", "mp-proc"],
        spec="nuspace.page",
        version="1",
        keep=lambda page: nu.let(
            lambda first, second: filled(page, first, second), first=one("one"), second=one("two")
        ),
    )


def broken():
    return nu.raise_(KeyError, "out of flour")


PAGES = {
    "notes": Notes,
    "failing": Failing,
    "report": Report,
    "log": Log,
    "longlog": LongLog,
    "switched": Switched,
    "switchedlist": SwitchedList,
    "grid": Grid,
    "tail": Tail,
    "feed": Feed,
    "oldest": Oldest,
    "book": Book,
    "longbook": LongBook,
    "unread": Unread,
    "longtail": LongTail,
    "longfeed": LongFeed,
    "inbox": Inbox,
    "gauge": Gauge,
    "counting": Counting,
    "once": OnceEach,
    "only": Only,
}

BODIES = (tab, says, fails, unbuildable, boots, follows, yields, pid, draws, runs)

SPECS = (
    *(Spec(body.__name__, "1", body) for body in BODIES),
    *(kind.spec(name, "1") for name, kind in PAGES.items()),
)

RECIPES = (
    Recipe("two", "Two Blocks.", two),
    Recipe("rowed", "A Page with two Blocks.", rowed),
    Recipe("broken", "It never works.", broken),
    *(Recipe(name, str(kind.__doc__), new_page(name)) for name, kind in PAGES.items()),
)
