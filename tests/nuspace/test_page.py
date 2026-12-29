"""A Page and its Blocks: real stores, a process for the Page, and a window that speaks the frames."""

from __future__ import annotations

import asyncio
import os
import signal
import socket
from contextlib import suppress

import pytest
import pytest_asyncio
from window import Window, free_port, until

import nu
import nuspace
import nustd.kv as kv
import nustd.redis.server as redis
from nucell.cell import Cell, add
from nucell.run import Runs, rules, run
from nucell.store import ROOT, Store, init_store
from nucell_std.pool import pool
from nucell_std.presets import presets
from nucell_std.state import State, state
from nuspace.page import Opened, PageState
from nuspace.session import served_sessions
from nuspace.std.blocks.markdown import Text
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
        assert await space.run(kv.atomic(state(PageState, space.page).order.fallback(None))) is None
