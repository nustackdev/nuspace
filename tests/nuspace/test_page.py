"""A Page and its Blocks: real stores, a process for the Page, and a window that speaks the frames."""

from __future__ import annotations

import asyncio
import os
import signal
import socket
from contextlib import suppress

import pytest
import pytest_asyncio
from testing_specs import Noted, Seen
from window import Window, free_port, until

import nu
import nuspace
import nustd.kv as kv
import nustd.redis.server as redis
from nucell.cell import Cell, add
from nucell.run import Runs, begin, rules, run
from nucell.store import ROOT, Store, init_store
from nucell_std.pool import pool
from nucell_std.presets import presets
from nucell_std.state import State, state
from nuspace.page import Page, arrangement, membership
from nuspace.page.arrangement import LayoutState
from nuspace.page.params import Opened
from nuspace.session import served_sessions
from nuspace.std.blocks import Text
from nustd.ui.core import WsSession
from nustd.ws_server import listen, run_once, session_for, sessions_fold


pytestmark = pytest.mark.timeout(60)

TAB = Cell.from_path("/tab")


class Space:
    """An open one with a Page in it, that each window shows."""

    def __init__(self, stores, port):
        self.stores, self.port = stores, port

    async def run(self, term):
        """Run a term as another process would, with stores of its own."""
        return (await nu.arun(nu.With(self.stores, body=term)))[0]

    async def open(self, recipe):
        """Add a Page and have the windows show it, and no other."""
        (page,) = await self.run(nuspace.add(recipe, ROOT))
        await self.run(kv.atomic(state(Opened, TAB).pages.set({page: {}})))
        self.page = page

    async def block(self, spec, args="", cls=("block",), parent=None):
        """Add a Block, the plain way."""
        parent = parent or self.page
        name = f"b{len(await self.run(Cell.from_id(parent).children().to_list()))}"
        new = add(parent, name, cls=list(cls), spec=f"testing.{spec}", version="1", args=args)
        await self.run(new)
        return await self.run(nu.Str(Cell.from_id(parent) / name))


@pytest_asyncio.fixture
async def space(tmp_path):
    port = free_port()
    url = redis.url_for(str(tmp_path / "redis"))
    stores = nu.With(
        *(
            kv.sqlite_navigator_redis(
                str(tmp_path / f"{name}.db"), tags=(tag,), redis_url=url, channel_prefix=name
            )
            for name, tag in (("store", Store), ("state", State))
        )
    )
    first = (
        init_store()
        >> add(ROOT, "tab", spec="testing.tab", version="1")
        >> nu.let(
            lambda ids: kv.atomic(state(Opened, TAB).pages[nu.List(ids)[0]].set({"team": "a"})),
            ids=nuspace.add("nuspace.page", ROOT),
        )
    )
    web = nu.With(
        listen(session_cls=WsSession, port=port, open_browser=False),
        served_sessions("127.0.0.1:0"),
        body=sessions_fold(lambda sid: session_for(sid, run_once(run(TAB)))),
    )
    around = (redis.server(str(tmp_path / "redis")), stores, rules(presets), pool(stores, spares=1))
    task = asyncio.create_task(nu.arun(nu.With(*around, body=first >> web)))

    def up():
        if task.done():
            task.result()
        with socket.socket() as probe:
            return probe.connect_ex(("127.0.0.1", port)) == 0

    await until(up, "the server")
    space = Space(stores, port)
    space.page = await space.run(nu.Str(Cell.from_path("/page")))
    yield space
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task


async def shown(window, page, *blocks):
    """The path of the PageRun of ``page``, once these are its rows."""

    def there():
        path = window.run_of(page)
        rows = window.tree[path].get("arrangement.rows") if path else None
        return rows == [{"kind": "block", "block": block} for block in blocks] and path

    return await until(there, f"the rows {blocks}")


def rows_sent(window, at):
    """Where in the frames of ``window`` the Page sent rows, and which Blocks they had."""
    return [
        (nr, [row["block"] for row in frame.payload["arrangement.rows"]])
        for nr, frame in enumerate(window.frames)
        if frame.op == "write" and frame.ref == at and "arrangement.rows" in frame.payload
    ]


async def drew(window, at, block, **values):
    """The path of the BlockRun of ``block``, once it drew these."""

    def there():
        path = window.run_of(block, at)
        return path and window.drawn(path) == values and path

    return await until(there, f"{values} of {block}")


async def test_a_page_shows_its_blocks_and_follows_who_comes_and_goes(space):
    a = await space.block("says", "args = {'text': 'a'}")
    async with Window(space.port) as window:
        at = await shown(window, space.page, a)
        path = await drew(window, at, a, said="a")
        await until(lambda: window.tree[path]["state"] == "ok")
        assert window.tree[path] == {
            "_": "BlockRun",
            "cell": a,
            "cls": ["block"],
            "state": "ok",
            "error": "",
        }
        b = await space.block("says", "args = {'text': 'b'}", cls=())
        await space.run(Cell.from_id(b).set_class(["block", "prose"]))
        await shown(window, space.page, a, b)
        path = await drew(window, at, b, said="b")
        assert window.tree[path]["cls"] == ["block", "prose"]
        await space.run(Cell.from_id(a).set_class([]))
        await shown(window, space.page, b)
        await until(lambda: not window.run_of(a, at))


async def test_a_new_block_lands_where_it_was_asked_for(space):
    a = await space.block("yields")
    async with Window(space.port) as window:
        at = await shown(window, space.page, a)
        # Whoever sees the Page can type at once, so by then it listens.
        listens = [
            nr
            for nr, frame in enumerate(window.frames)
            if frame.op == "watch" and (frame.ref, frame.payload["event"]) == (at, "membership.add")
        ]
        assert listens < [rows_sent(window, at)[0][0]]

        async def add(recipe, after):
            token = f"t{len(window.commands)}"
            await window.says(at, "membership.add", token=token, recipe=recipe, after=after)
            said = await until(lambda: [c for c in window.commands if c["token"] == token])
            return said[0]

        b = (await add("nuspace.markdown", a))["block"]
        await shown(window, space.page, a, b)
        # Who asked knows it before it shows, and the rows go out only when they are others.
        (answered,) = [nr for nr, f in enumerate(window.frames) if f.op == "membership.added"]
        (_, before), (then, after) = rows_sent(window, at)
        assert (before, after) == ([a], [a, b])
        assert answered < then
        top = (await add("nuspace.markdown", None))["block"]
        one = (await add("testing.two", a))["block"]
        await until(lambda: len(window.tree[at]["arrangement.rows"]) == 5)
        two = window.tree[at]["arrangement.rows"][3]["block"]
        await shown(window, space.page, top, a, one, two, b)
        await drew(window, at, two, said="two")
        names = await space.run(Cell.from_id(space.page).children().map(lambda c: c.name).to_list())
        assert names == ["b0", "markdown", "markdown-2", "two", "two-2"]

        refused = await add("testing.broken", a)
        assert (refused["block"], refused["error"]) == ("", "'out of flour'")
        assert "has no Recipe nope" in (await add("testing.nope", a))["error"]

        await window.says(at, "membership.remove", blocks=[a, two, "nope"])
        await shown(window, space.page, top, one, b)
        # Back in their places, and running. One that was not removed stays where it is.
        await window.says(at, "membership.restore", blocks=[a, two, b])
        await shown(window, space.page, top, a, one, two, b)
        await drew(window, at, two, said="two")
        await window.says(at, "membership.remove", blocks=[a, two])
        await shown(window, space.page, top, one, b)
        # Added by a program, it is not in the order, so it comes last.
        (last,) = await space.run(nuspace.add("nuspace.markdown", space.page, text="hi"))
        await shown(window, space.page, top, one, b, last)
        await drew(window, at, last, text="hi")


async def test_a_new_cell_gets_the_first_name_that_is_free(space):
    page = Cell.from_id(space.page)

    async def new():
        (id,) = await space.run(nuspace.add("nuspace.markdown", space.page))
        return await space.run(Cell.from_id(id).name)

    assert [await new() for _ in range(4)] == ["markdown", "markdown-2", "markdown-3", "markdown-4"]
    # What is given up is free again, whichever way it was.
    await space.run((page / "markdown-2").detach())
    await space.run((page / "markdown").set_name("intro"))
    assert [await new() for _ in range(3)] == ["markdown", "markdown-2", "markdown-5"]
    # Two at once, as from two windows.
    assert set(await asyncio.gather(new(), new())) == {"markdown-6", "markdown-7"}

    # Past a hundred it doesn't try them all, and there is no gap at the end.
    many = nu.ForRangeDo(8, 231, lambda nr: add(page, nu.Str("markdown-") + nu.str(nr)))
    await space.run(kv.atomic(many))
    assert [await new() for _ in range(2)] == ["markdown-231", "markdown-232"]
    await space.run((page / "markdown-40").detach())
    assert await new() == "markdown-40"


async def test_blocks_are_put_in_rows_and_strips(space):
    a, b, c, d = [await space.block("yields") for _ in range(4)]

    def alone(*ids):
        return [{"kind": "block", "block": id} for id in ids]

    def strip(*columns):
        share = 1 / len(columns)
        return {"kind": "strip", "columns": [{"blocks": ids, "share": share} for ids in columns]}

    async with Window(space.port) as window, Window(space.port) as other:
        at, there = [await shown(each, space.page, a, b, c, d) for each in (window, other)]

        async def shows(*rows):
            for each, path in ((window, at), (other, there)):
                await until(
                    lambda e=each, p=path: e.tree[p]["arrangement.rows"] == list(rows), str(rows)
                )

        await window.says(at, "arrangement.reorder", rows=alone(d, a, b, c))
        await shows(*alone(d, a, b, c))
        # One that it forgot comes last, and one that isn't there is left out.
        await window.says(at, "arrangement.reorder", rows=[strip([c], [a, "nope"]), *alone(b)])
        await shows(strip([c], [a]), *alone(b, d))
        # What is no row changes nothing, and is no reason to end.
        await window.says(at, "arrangement.reorder", rows=[{"kind": "strip", "columns": []}])
        await window.says(at, "arrangement.reorder")

        add = {"recipe": "testing.two", "token": "t", "after": a}
        await window.says(at, "membership.add", **add)
        await until(
            lambda: len(str(window.tree[at]["arrangement.rows"][0])) > len(str(strip([c], [a, b])))
        )
        one = window.commands[0]["block"]
        two = window.tree[at]["arrangement.rows"][0]["columns"][1]["blocks"][2]
        await shows(strip([c], [a, one, two]), *alone(b, d))
        # A strip closes over what is removed, and opens again for it.
        await window.says(at, "membership.remove", blocks=[c, b])
        await shows(
            {"kind": "strip", "columns": [{"blocks": [a, one, two], "share": 1}]}, *alone(d)
        )
        await window.says(at, "membership.restore", blocks=[b, c])
        await shows(strip([c], [a, one, two]), *alone(b, d))


async def test_a_block_goes_to_another_page_and_comes_last_there(space):
    a, b = [await space.block("yields") for _ in range(2)]
    (other,) = await space.run(nuspace.add("nuspace.page", ROOT))
    async with Window(space.port) as window, Window(space.port, "testing2") as there:
        at = await shown(window, space.page, a, b)
        strip = {"kind": "strip", "columns": [{"blocks": [id], "share": 0.5} for id in (a, b)]}
        await window.says(at, "arrangement.reorder", rows=[strip])
        await until(lambda: window.tree[at]["arrangement.rows"] == [strip])
        home = space.page
        # It has one of the same name already, and a strip.
        space.page = other
        taken = [await space.block("yields") for _ in range(2)]
        opened = state(Opened, TAB).pages
        await space.run(kv.atomic(opened.set({home: {}, other: {}})))
        place = await shown(there, other, *taken)
        put = {**strip, "columns": [{"blocks": [id], "share": 0.5} for id in taken]}
        await there.says(place, "arrangement.reorder", rows=[put])
        await until(lambda: there.tree[place]["arrangement.rows"] == [put])

        await window.says(at, "membership.move", block=a, page=other)
        alone = [{"kind": "block", "block": id} for id in (b, a)]
        await until(lambda: window.tree[at]["arrangement.rows"] == alone[:1])
        await until(lambda: there.tree[place]["arrangement.rows"] == [put, alone[1]])
        assert await space.run(Cell.from_id(a).parent()) == other
        # Not to what is no Page, and not what is no Block of this one.
        await window.says(at, "membership.move", block=b, page=a)
        await window.says(at, "membership.move", block=taken[0], page=home)
        await window.says(at, "membership.remove", blocks=[b])
        await until(lambda: window.tree[at]["arrangement.rows"] == [])
        assert await space.run(Cell.from_id(b).parent().is_null())
        assert there.tree[place]["arrangement.rows"] == [put, alone[1]]


async def test_a_page_of_its_own_kind_does_what_its_line_says(space):
    await space.open("testing.notes")

    async def count():
        return await space.run(kv.atomic(state(Noted, space.page).count.fallback(None)))

    a = await space.block("says", "args = {'text': 'a'}")
    async with Window(space.port) as window:
        at = await shown(window, space.page, a)
        await drew(window, at, a, said="a")
        add = {"recipe": "nuspace.markdown", "token": "t", "after": None}
        await window.says(at, "membership.add", **add)
        await until(lambda: window.commands)
        await shown(window, space.page, window.commands[0]["block"], a)
        while await count() != 2:
            await asyncio.sleep(0.05)
        assert (at, "membership.remove") not in window.watched


def kind_of(window, at):
    """What the Page says of its kind, once it has shown its rows."""
    names = ("view.", "viewport.", "membership.")
    return {name: value for name, value in window.tree[at].items() if name.startswith(names)}


DOC = {
    "view.width": "doc",
    "view.frame": "full",
    "view.gutter": True,
    "membership.add.enabled": True,
    "membership.remove.enabled": True,
    "viewport.scroll.enabled": True,
}
REPORT = {
    "view.width": "board",
    "view.frame": "full",
    "view.gutter": False,
    "viewport.scroll.enabled": True,
    "viewport.screen.enabled": True,
}
LONG_LOG = {
    "view.width": "full",
    "view.frame": "bare",
    "view.gutter": True,
    "membership.remove.enabled": True,
    "viewport.follow": "bottom",
    "viewport.virtualize.enabled": True,
}


async def test_a_page_says_its_kind_once_before_its_blocks(space):
    async with Window(space.port) as window:
        for recipe, kind in (
            (None, DOC),
            ("testing.report", REPORT),
            ("testing.longlog", LONG_LOG),
        ):
            if recipe:
                await space.open(recipe)
            block = await space.block("yields")
            at = await shown(window, space.page, block)
            assert kind_of(window, at) == kind
            sent = [
                nr
                for nr, frame in enumerate(window.frames)
                if frame.op == "write" and frame.ref == at and "view.width" in frame.payload
            ]
            assert len(sent) == 1
            assert sent[0] < rows_sent(window, at)[0][0]
            asks = {"add", "remove"} & {
                event.removeprefix("membership.") for ref, event in window.watched if ref == at
            }
            assert asks == {
                name for name in ("add", "remove") if f"membership.{name}.enabled" in kind
            }


async def test_a_program_reads_its_viewport_and_drives_it(space):
    await space.open("testing.report")
    seen = state(Seen, space.page)

    async def kept(ref, value):
        while await space.run(kv.atomic(nu.If(ref.exists(), ref.extract(), None))) != value:
            await asyncio.sleep(0.05)

    async def told(to):
        """The command that comes when it is told to go there."""
        nr = len(window.commands)
        await space.run(kv.atomic(seen.way.set(to)))
        return (await until(lambda: window.commands[nr:]))[0]

    async with Window(space.port) as window:
        at = await shown(window, space.page)
        window.fields["viewport.size"] = {"w": 800, "h": 600}
        await window.says(at, "viewport.resized", w=1, h=1)
        await kept(seen.size, {"w": 800, "h": 600})
        window.fields["viewport.scroll"] = {"top": 5, "height": 600, "max": 900}
        await window.says(at, "viewport.scrolled", top=4.5, height=600, max=900)
        await kept(seen.scrolled, {"top": 4.5, "height": 600, "max": 900})
        await kept(seen.scroll, {"top": 5, "height": 600, "max": 900})

        said = [await told(to) for to in ("top", "bottom", "some-block", "top")]
        assert {one["op"] for one in said} == {"viewport.scroll_to"}
        assert [(one["to"], one["block"], one["smooth"]) for one in said] == [
            ("top", "", False),
            ("bottom", "", True),
            ("block", "some-block", False),
            ("top", "", False),
        ]
        # Each is done once, so each has a name of its own.
        assert len({one["seq"] for one in said}) == 4
        assert await told("follow") == {"op": "viewport.follow", "ref": at, "mode": "bottom"}
        assert await told("stay") == {"op": "viewport.follow", "ref": at, "mode": "none"}


async def test_a_part_that_fails_ends_neither_the_page_nor_its_blocks(space):
    await space.open("testing.failing")
    draws = await space.block("draws")
    async with Window(space.port) as window:
        at = await shown(window, space.page, draws)
        block = await until(lambda: (p := window.run_of(draws, at)) and window.drawn(p) and p)
        # The one that fails once does what it is for the next time.
        await until(lambda: [c for c in window.commands if c["error"] == "it works now"])
        while await space.run(kv.atomic(state(Noted, space.page).tries.fallback(0))) < 3:
            await asyncio.sleep(0.05)
        # All else goes on, in the same Runs.
        seen = len(window.frames)
        await until(lambda: any(f.ref == (*block, "said") for f in window.frames[seen:]))
        assert (window.run_of(space.page), window.run_of(draws, at)) == (at, block)
        assert window.tree[at]["state"] == window.tree[block]["state"] == "going"
        more = await space.block("says", "args = {'text': 'more'}")
        await shown(window, space.page, draws, more)
        await drew(window, at, more, said="more")
        assert await space.run(kv.atomic(state(Noted, space.page).count.fallback(None))) == 2


async def test_a_page_without_a_window_runs_its_blocks(space):
    block = await space.block("yields")
    going = asyncio.create_task(space.run(run(space.page)))
    while block not in await space.run(Runs.by_state("ok").map(lambda run: run.cell).to_list()):
        assert not going.done()
        await asyncio.sleep(0.05)
    going.cancel()
    with suppress(asyncio.CancelledError):
        await going


def test_a_kind_of_page_has_one_arrangement():
    class Bare(Page, membership.Add):
        pass

    class Grid(arrangement.Layout):
        pass

    class Stack(arrangement.Arrangement):
        pass

    class Both(Page, Grid, Stack):
        pass

    class Fine(Page, Grid):
        pass

    with pytest.raises(TypeError, match="Bare has none"):
        Bare.spec("bare", "1")
    with pytest.raises(TypeError, match="Both has Layout, Stack"):
        Both.spec("both", "1")
    assert Fine.spec("fine", "1").name == "fine"


def test_a_page_looks_in_a_way_there_is():
    class Wide(Page, arrangement.Layout):
        width = "wide"

    class Boxed(Page, arrangement.Layout):
        frame = "boxed"

    with pytest.raises(ValueError, match="Wide has 'wide', which is none of doc, board, full"):
        Wide.spec("wide", "1")
    with pytest.raises(ValueError, match="Boxed has 'boxed'"):
        Boxed.spec("boxed", "1")


async def test_a_viewport_goes_only_where_there_is():
    from nuspace.page.refs import here

    view = here().viewport
    with pytest.raises(ValueError, match="one of top, bottom, block, not middle"):
        await nu.arun(view.scroll_to("middle"))
    with pytest.raises(ValueError, match="one of bottom, none, not top"):
        await nu.arun(view.follow("top"))


async def test_a_failed_block_says_why_and_runs_again_when_asked(space):
    fails, never = await space.block("fails"), await space.block("unbuildable")
    async with Window(space.port) as window:
        at = await shown(window, space.page, fails, never)
        for block, why in ((fails, "ValueError: no such column"), (never, "no such column")):
            path = await until(
                lambda b=block: (
                    (p := window.run_of(b, at)) and window.tree[p]["state"] == "failed" and p
                )
            )
            assert why in window.tree[path]["error"]
            assert not window.drawn(path)
        await window.says(at, "block.restart", block=fails)
        path = await drew(window, at, fails, said="drawn")
        await until(lambda: window.tree[path]["state"] == "ok")
        before = window.run_of(never, at)
        await window.says(at, "block.restart", block=never)
        await until(lambda: window.run_of(never, at) not in (before, None))
        # One that isn't there is no reason to end.
        await window.says(at, "block.restart", block="nope")
        await window.says(at, "membership.remove", blocks=[never])
        await shown(window, space.page, fails)


async def test_a_window_shows_the_last_run_that_its_own_page_began(space):
    a, b = await space.block("pid"), await space.block("pid")
    async with Window(space.port) as window, Window(space.port) as other:
        at, there = await shown(window, space.page, a, b), await shown(other, space.page, a, b)

        async def another(window, at, block):
            """The node of the next Run of ``block``, once somebody restarts it here."""
            old = await until(lambda: window.run_of(block, at))
            await window.says(at, "block.restart", block=block)
            return await until(lambda: (p := window.run_of(block, at)) != old and p)

        theirs = await until(lambda: other.run_of(a, there))
        mine = await another(window, at, a)
        # One that no Page began is newer still.
        await space.run(begin(a))
        # By the time this one is there, the other window has heard of both.
        await another(other, there, b)
        assert other.run_of(a, there) == theirs
        await another(other, there, a)
        await another(window, at, b)
        assert window.run_of(a, at) == mine
        assert await another(window, at, a) != mine


async def test_a_page_whose_process_is_killed_says_so_and_comes_back(space):
    block = await space.block("pid")
    async with Window(space.port) as window, Window(space.port) as other:
        at, there = await shown(window, space.page, block), await shown(other, space.page, block)

        async def pid(window, at):
            path = await until(
                lambda: (p := window.run_of(block, at)) and window.drawn(p).get("said") and p
            )
            return int(window.drawn(path)["said"])

        mine, theirs = await pid(window, at), await pid(other, there)
        assert len({mine, theirs, os.getpid()}) == 3
        os.kill(mine, signal.SIGKILL)
        await until(lambda: window.tree.get(at, {}).get("state") == "failed")
        assert window.tree[at]["error"]
        assert not window.drawn(at)
        assert await pid(other, there) == theirs
        await window.says(("pages",), "page.restart", page=space.page)
        at = await shown(window, space.page, block)
        assert await pid(window, at) not in (mine, theirs)


async def test_a_block_draws_in_its_own_place_and_nowhere_else(space):
    other = await space.block("says", "args = {'text': 'other'}", cls=(), parent=ROOT)
    boots, stays, yields, runs = (
        await space.block("boots"),
        await space.block("says", "args = {'text': 'stays'}"),
        await space.block("yields"),
        await space.block("runs", f"args = {{'cell': {other!r}}}"),
    )
    async with Window(space.port) as window:
        at = await shown(window, space.page, boots, stays, yields, runs)
        await drew(window, at, boots, second="b")
        await drew(window, at, stays, said="stays")
        path = await drew(window, at, yields)
        await until(lambda: window.tree[path]["state"] == "ok")
        # What a Block runs has no place, so it says there is no window.
        path = window.run_of(runs, at)
        await until(lambda: "Session" in str(window.drawn(path).get("said")))


async def test_a_block_in_a_process_of_its_own_draws_in_its_place(space):
    own = await space.block("pid", cls=("block", "mp-proc"))
    boots = await space.block("boots", cls=("block", "mp-proc"))
    plain, beside = await space.block("pid"), await space.block("pid")
    async with Window(space.port) as window:
        at = await shown(window, space.page, own, boots, plain, beside)

        async def pid(block):
            path = await until(lambda: (p := window.run_of(block, at)) and window.drawn(p) and p)
            return int(window.drawn(path)["said"])

        mine = await pid(own)
        assert mine not in (await pid(plain), os.getpid())
        assert await pid(plain) == await pid(beside)
        await drew(window, at, boots, second="b")
        # It dies alone, and comes back when asked.
        os.kill(mine, signal.SIGKILL)
        path = window.run_of(own, at)
        await until(lambda: window.tree.get(path, {}).get("state") == "failed")
        await window.says(at, "block.restart", block=own)
        await until(lambda: window.run_of(own, at) not in (path, None))
        assert await pid(own) not in (mine, await pid(plain))


async def test_a_window_that_goes_while_its_page_draws_is_no_failure(space):
    blocks = [await space.block("draws"), await space.block("draws", cls=("block", "mp-proc"))]
    async with Window(space.port) as other:
        there = await shown(other, space.page, *blocks)
        async with Window(space.port) as window:
            at = await shown(window, space.page, *blocks)
            for block in blocks:
                await until(
                    lambda b=block: (p := window.run_of(b, at)) and "said" in window.drawn(p)
                )

        async def ended():
            return await space.run(Runs.by_state("cancelled").map(lambda run: run.cell).to_list())

        while not {space.page, *blocks} <= set(await ended()):
            await asyncio.sleep(0.05)
        assert await space.run(Runs.by_state("failed").to_list()) == []
        # The other one goes on.
        for block in blocks:
            seen = len(other.frames)
            path = other.run_of(block, there)
            await until(lambda p=path, n=seen: any(f.ref == (*p, "said") for f in other.frames[n:]))


async def test_a_text_is_the_same_in_two_windows_and_the_params_are_followed(space):
    (text,) = await space.run(nuspace.add("nuspace.markdown", space.page, text="hi"))
    params = await space.block("follows")
    async with Window(space.port) as window, Window(space.port) as other:
        at, there = [await shown(w, space.page, text, params) for w in (window, other)]
        mine = await drew(window, at, text, text="hi")
        await drew(other, there, text, text="hi")
        await window.says((*mine, "text"), "change", value="ho")
        # The editor holds a text for stored only once it is read.
        await until(lambda: (*mine, "text") in window.read)
        await drew(other, there, text, text="ho")
        assert await space.run(kv.atomic(nu.Str(state(Text, text).text))) == "ho"
        await drew(window, at, params, said="{'team': 'a'}")
        await space.run(kv.atomic(state(Opened, TAB).pages[space.page].set({"team": "b"})))
        path = await drew(window, at, params, said="{'team': 'b'}")
        assert path[:2] == at
        assert (
            await space.run(kv.atomic(state(LayoutState, space.page).rows.fallback(None))) is None
        )
