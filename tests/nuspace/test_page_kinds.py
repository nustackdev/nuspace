"""What a class line may be, what a Page says of it, and what each part of the protocol sends."""

from __future__ import annotations

import asyncio
import itertools
import os
import re
from pathlib import Path

import pytest
from paged import drew, shown
from testing_specs import Switches
from window import Window, until

import nu
import nuspace
import nustd.kv as kv
from nucell.cell import Cell
from nucell.run import Here, Runs
from nucell.store import ROOT
from nucell_std.state import state
from nuspace.page import Page, arrangement, executors, membership, viewport
from nuspace.page.arrangement import LayoutState
from nuspace.page.refs import here
from nuspace.std.pages import Board, Chat, Doc, List
from nustd.ui.core import Session


pytestmark = pytest.mark.timeout(60)

WIRE = Path(__file__).parents[2] / "pkgs/ts/nuspace-ui/src/core/wire.ts"


# --- the class line ---


def test_a_line_has_one_arrangement_or_none():
    class Both(Page, arrangement.List, arrangement.Layout):
        pass

    with pytest.raises(TypeError, match="has List, Layout"):
        Both.spec("both", "1")
    assert Page.spec("only", "1").name == "only"
    assert isinstance(Page.program(), nu.Nu)


@pytest.mark.parametrize("part", [membership.Add, membership.Remove])
def test_membership_needs_an_arrangement(part):
    with pytest.raises(TypeError, match="needs an arrangement"):
        type("Loose", (Page, part), {}).spec("loose", "1")


def test_an_executor_needs_its_parts_in_the_line():
    lazy = executors.web.lazy_list()

    class Rows(Page, arrangement.Layout, viewport.Scroll):
        executor = lazy

    class Eager(Page, arrangement.List):
        executor = lazy

    with pytest.raises(TypeError, match="LazyList needs List"):
        Rows.spec("rows", "1")
    with pytest.raises(TypeError, match="LazyList needs List"):
        Doc.program(executor=lazy)
    with pytest.raises(TypeError, match="needs lazy = True"):
        Eager.spec("eager", "1")


def test_an_arrangement_says_what_it_lacks():
    class Mute(arrangement.Arrangement):
        kind = "list"

    class Kindless(arrangement.Arrangement):
        @classmethod
        def show(cls, ref):
            return nu.Park()

    class Rows(Kindless):
        kind = "layout"

    for part, lacks in ((Mute, "needs a method show"), (Kindless, "needs a kind, list or layout")):
        with pytest.raises(TypeError, match=lacks):
            type("Mine", (Page, part), {}).spec("mine", "1")
    assert type("Mine", (Page, Rows), {}).spec("mine", "1").name == "mine"


async def test_rows_that_nobody_keeps_are_not_offered_to_be_moved():
    class Rows(arrangement.Arrangement):
        kind = "layout"

    class Kept(Rows):
        @classmethod
        def put(cls, ids, at, ensure=nu.Noop()):  # noqa: B008
            return nu.Noop()

    said = [(await told(kind.enable(here())))[0][1] for kind in (Rows, Kept)]
    assert [one["arrangement.enabled"] for one in said] == [False, True]


def test_the_newest_are_first_or_the_end_is_followed():
    class Both(Page, arrangement.List, viewport.Follow):
        lazy = True
        newest_first = True

    with pytest.raises(TypeError, match="pick one"):
        Both.spec("both", "1")


def test_each_switch_is_on_when_its_part_is_in_the_line_and_not_turned_off():
    parts = {
        "scroll_enabled": viewport.Scroll,
        "screen_enabled": viewport.Screen,
        "virtualize_enabled": viewport.Virtualize,
        "follows": viewport.Follow,
        "add_enabled": membership.Add,
        "remove_enabled": membership.Remove,
    }
    for count in range(1, len(parts) + 1):
        for some in itertools.combinations(parts.values(), count):
            line = type("Line", (Page, arrangement.List, *some), {})
            for says, part in parts.items():
                # A category that has no part in the line has none of this either.
                assert getattr(line, says, False) is (part in some)
    off = dict.fromkeys(
        ("scroll_enabled", "screen_enabled", "virtualize_enabled", "add_enabled"), False
    )
    line = type("Off", (Page, arrangement.List, *parts.values()), off)
    assert [getattr(line, says) for says in parts] == [False, False, False, True, False, True]


def test_the_kinds_nuspace_brings():
    add, remove, scroll = membership.Add, membership.Remove, viewport.Scroll
    assert all(issubclass(Doc, part) for part in (arrangement.Layout, add, remove, scroll))
    assert all(issubclass(List, part) for part in (arrangement.List, add, remove, scroll))
    assert issubclass(Board, Doc)
    assert (Doc.width, Board.width, Chat.width, Chat.frame) == ("doc", "board", "doc", "bare")
    assert (Chat.lazy, Chat.window, Chat.page, List.lazy) == (True, 60, 20, False)
    assert Chat.starts_newest() and not List.starts_newest()
    assert not issubclass(Chat, (remove, scroll))
    assert isinstance(Chat.executor, executors.web.LazyList)
    assert isinstance(Doc.executor, executors.Supervise)


# --- what goes out ---


class Told(Session):
    """A window that only keeps what it is sent."""

    def __init__(self):
        self.frames = []

    async def send(self, frame):
        self.frames.append((frame.op, frame.payload))

    async def aread(self, path, field=None):
        raise NotImplementedError

    def subscribe(self, path, event=None):
        raise NotImplementedError


async def told(*terms):
    """What these send, one after the other."""
    window = Told()
    # As a Run has it.
    term = nu.let(Here, nu.Sequential(*terms), run="r", cell="c", path="/c")
    await nu.arun(term, nu.Context().bind(Session, window))
    return window.frames


async def test_each_term_of_the_ref_sends_what_its_name_says():
    page = here()
    rows = [{"kind": "block", "block": "a"}]
    assert await told(
        page.arrangement.enable("layout", True),
        page.arrangement.enable("list", False, lazy=True),
        page.arrangement.set_enabled(False),
        page.arrangement.show_rows(rows),
        page.arrangement.insert(["a", "b"]),
        page.arrangement.insert(["c"], after="a"),
        page.arrangement.remove(["b"]),
        page.arrangement.clear(),
        page.membership.enable(True, False),
        page.membership.set_add(False),
        page.membership.set_remove(True),
        page.membership.added("t", block="a"),
        page.membership.added("t", error="no"),
        page.viewport.enable(True, False),
        page.viewport.enable(False, True, virtualize=True),
        page.viewport.follow(),
        page.view.set("board", "bare", False),
    ) == [
        (
            "write",
            {
                "arrangement.kind": "layout",
                "arrangement.enabled": True,
                "arrangement.lazy.enabled": False,
            },
        ),
        (
            "write",
            {
                "arrangement.kind": "list",
                "arrangement.enabled": False,
                "arrangement.lazy.enabled": True,
            },
        ),
        ("write", {"arrangement.enabled": False}),
        ("write", {"arrangement.rows": rows}),
        ("arrangement.insert", {"ids": ["a", "b"], "after": ""}),
        ("arrangement.insert", {"ids": ["c"], "after": "a"}),
        ("arrangement.remove", {"ids": ["b"]}),
        ("arrangement.clear", {}),
        ("write", {"membership.add.enabled": True, "membership.remove.enabled": False}),
        ("write", {"membership.add.enabled": False}),
        ("write", {"membership.remove.enabled": True}),
        ("membership.added", {"token": "t", "block": "a", "error": ""}),
        ("membership.added", {"token": "t", "block": "", "error": "no"}),
        (
            "write",
            {
                "viewport.scroll.enabled": True,
                "viewport.screen.enabled": False,
                "viewport.virtualize.enabled": False,
            },
        ),
        (
            "write",
            {
                "viewport.scroll.enabled": False,
                "viewport.screen.enabled": True,
                "viewport.virtualize.enabled": True,
            },
        ),
        ("viewport.follow", {"mode": "bottom"}),
        ("write", {"view.width": "board", "view.frame": "bare", "view.gutter": False}),
    ]


@pytest.mark.parametrize(
    ("wrong", "says"),
    [
        (
            lambda page: page.arrangement.enable("grid", True),
            "a kind is one of list, layout, none, not grid",
        ),
        (lambda page: page.view.set("wide", "full", True), "a width is one of doc, board, full"),
        (lambda page: page.view.set("doc", "thin", True), "a frame is one of full, bare, not thin"),
    ],
)
async def test_what_there_is_none_of_is_refused_and_nothing_is_sent(wrong, says):
    window = Told()
    with pytest.raises(ValueError, match=says):
        await nu.arun(
            nu.let(Here, wrong(here()), run="r", cell="c", path="/c"),
            nu.Context().bind(Session, window),
        )
    assert window.frames == []


def test_the_browser_spells_every_name_as_python_does():
    package = Path(nuspace.__file__).parent / "page"
    spelled = r'"((?:arrangement|membership|viewport|view)\.[a-z_.]+)"'
    here_, there = (
        {name for file in files for name in re.findall(spelled, file.read_text())}
        for files in (package.rglob("ref*.py"), [WIRE])
    )
    here_ |= set(re.findall(spelled, (package / "view.py").read_text()))
    assert here_ == there


# --- in a window ---


async def test_a_page_is_made_as_wide_as_it_is_asked_for(space):
    (page,) = await space.run(nuspace.add("nuspace.page", ROOT, width="full", gutter=False))
    assert await space.run(Cell.from_id(page).args) == "args = {'width': 'full', 'gutter': False}"
    await space.shows(page)
    async with Window(space.port) as window:
        at = await shown(window, page)
        said = window.tree[at]
        assert (said["view.width"], said["view.frame"]) == ("full", "full")
        assert said["view.gutter"] is False
        # There is no such width: that is told, the rest is said, and its Blocks run.
        (wrong,) = await space.run(nuspace.add("nuspace.board", ROOT, width="wide"))
        block = await space.block("says", "args = {'text': 'a'}", parent=wrong)
        await space.shows(wrong)
        at = await shown(window, wrong, block)
        await drew(window, at, block, said="a")
        assert window.tree[at]["state"] == "going"
        assert "view.width" not in window.tree[at]
        assert window.tree[at]["membership.add.enabled"] is True
        said = [c["error"] for c in window.commands if c["op"] == "refused"]
        assert said == ["a width is one of doc, board, full, not wide"]


async def test_switches_are_turned_while_the_page_is_open(space):
    await space.open("testing.switched")
    said = state(Switches, space.page)
    a = await space.block("yields")
    async with Window(space.port) as window:
        at = await shown(window, space.page, a)
        assert window.tree[at]["arrangement.enabled"] is False
        assert "membership.add.enabled" not in window.tree[at]
        for slot, name in (
            (said.arrange, "arrangement.enabled"),
            (said.add, "membership.add.enabled"),
            (said.remove, "membership.remove.enabled"),
        ):
            for on in (True, False, True):
                await space.run(kv.atomic(slot.set(on)))
                await until(lambda n=name, on=on: window.tree[at].get(n) is on)
        await space.run(kv.atomic(said.width.set("full")))
        await until(lambda: window.tree[at]["view.width"] == "full")
        # What is on now works, though the line has neither ``Add`` nor ``Remove``.
        add = {"recipe": "nuspace.markdown", "token": "t", "at": {"after": a}}
        await window.says(at, "membership.add", **add)
        b = (await until(lambda: window.commands))[0]["block"]
        await shown(window, space.page, a, b)
        await window.says(at, "membership.remove", blocks=[a])
        await shown(window, space.page, b)
        await window.says(at, "membership.restore", blocks=[a], at={})
        await shown(window, space.page, a, b)
        rows = [{"kind": "block", "block": id} for id in (b, a)]
        await window.says(at, "arrangement.place", blocks=[], at={"rows": rows})
        await shown(window, space.page, b, a)


def _seen(window, at):
    return [
        row.get("block") or [column["blocks"] for column in row["columns"]]
        for row in window.tree[at]["arrangement.rows"]
    ]


async def test_blocks_are_laid_out_by_how_wide_the_page_is(space):
    await space.open("testing.grid")
    ids = [await space.block("yields") for _ in range(4)]
    async with Window(space.port) as window:
        at = await shown(window, space.page, *ids)

        def seen():
            return _seen(window, at)

        await window.says(at, "viewport.resized", w=1000, h=600)
        a, b, c, d = ids
        await until(lambda: seen() == [[[a], [b], [c]], d])
        # A new one joins, a drag changes the order and not the grid, and one that goes leaves no hole.
        e = await space.block("yields")
        await until(lambda: seen() == [[[a], [b], [c]], [[d], [e]]])
        rows = [{"kind": "block", "block": id} for id in (e, a, b, c, d)]
        await window.says(at, "arrangement.place", blocks=[], at={"rows": rows})
        await until(lambda: seen() == [[[e], [a], [b]], [[c], [d]]])
        await window.says(at, "membership.remove", blocks=[a])
        await until(lambda: seen() == [[[e], [b], [c]], d])
        await window.says(at, "membership.restore", blocks=[a], at={})
        await until(lambda: seen() == [[[e], [a], [b]], [[c], [d]]])
        await window.says(at, "viewport.resized", w=500, h=600)
        await until(lambda: seen() == [e, a, b, c, d])

        # Another window is as wide as it is, and neither makes the other write.
        async with Window(space.port, "testing2") as other:
            there = await shown(other, space.page, e, a, b, c, d)
            await other.says(there, "viewport.resized", w=900, h=600)
            wide = [[[e], [a], [b]], [[c], [d]]]
            await until(lambda: _seen(other, there) == wide)
            await asyncio.sleep(0.5)
            before = len(window.frames), len(other.frames)
            await asyncio.sleep(1)
            assert (len(window.frames), len(other.frames)) == before
            assert (seen(), _seen(other, there)) == ([e, a, b, c, d], wide)


async def test_a_page_with_no_arrangement_only_runs(space):
    await space.open("testing.only")
    block = await space.block("says", "args = {'text': 'a'}")
    async with Window(space.port) as window:
        at = await until(lambda: window.run_of(space.page))
        await until(lambda: window.tree[at].get("arrangement.kind") == "none")
        while block not in await space.run(Runs.by_state("ok").map(lambda run: run.cell).to_list()):
            await asyncio.sleep(0.05)
        assert "arrangement.rows" not in window.tree[at]
        assert at not in window.lists
        assert window.run_of(block, at) is None


async def test_blocks_run_where_the_class_of_the_page_says(space):
    await space.open("nuspace.list")
    await space.run(Cell.from_id(space.page).add_class("mp-children"))
    blocks = [await space.block("pid") for _ in range(2)]
    async with Window(space.port) as window:
        at = await shown(window, space.page, *blocks)

        async def pid(block):
            path = await until(lambda: (p := window.run_of(block, at)) and window.drawn(p) and p)
            return int(window.drawn(path)["said"])

        pids = [await pid(block) for block in blocks]
        assert len({*pids, os.getpid()}) == 3
    assert await space.run(Runs.by_state("failed").to_list()) == []


async def test_a_recipe_makes_a_page_with_its_first_blocks_side_by_side(space):
    (page,) = await space.run(nuspace.add("testing.rowed", ROOT))
    one, two = await space.run(Cell.from_id(page).children().to_list())
    rows = await space.run(kv.atomic(state(LayoutState, page).rows.extract()))
    columns = [{"blocks": [one], "share": 0.7}, {"blocks": [two], "share": 0.3}]
    assert rows == [{"kind": "strip", "columns": columns}]
    await space.shows(page)
    async with Window(space.port) as window:
        at = await until(lambda: window.run_of(page))
        await until(lambda: window.tree[at].get("arrangement.rows") == rows)
        await drew(window, at, two, said="two")
