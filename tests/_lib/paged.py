"""A space with a Page in it: real stores, a process for the Page, and a window for each test to open."""

from __future__ import annotations

import asyncio
import itertools
import socket
from contextlib import suppress

import pytest_asyncio
from window import free_port, until

import nu
import nuspace
import nustd.kv as kv
import nustd.redis.server as redis
from nucell.cell import Cell, add
from nucell.run import rules, run
from nucell.store import ROOT, Store, init_store
from nucell_std.pool import pool
from nucell_std.presets import presets
from nucell_std.state import State, state
from nuspace.page.params import Opened
from nuspace.session import served_sessions
from nustd.ui.core import WsSession
from nustd.ws_server import listen, run_once, session_for, sessions_fold


__all__ = ["TAB", "Space", "drew", "shown", "space"]


TAB = Cell.from_path("/tab")


class Space:
    """An open one with a Page in it, that each window shows."""

    def __init__(self, stores, port):
        self.stores, self.port = stores, port
        self._names = (f"b{nr}" for nr in itertools.count())

    async def run(self, term):
        """Run a term as another process would, with stores of its own."""
        return (await nu.arun(nu.With(self.stores, body=term)))[0]

    async def open(self, recipe):
        """Add a Page and have the windows show it, and no other."""
        (self.page,) = await self.run(nuspace.add(recipe, ROOT))
        await self.shows(self.page)

    async def shows(self, *pages):
        """Have the windows show these, and no others."""
        await self.run(kv.atomic(state(Opened, TAB).pages.set({page: {} for page in pages})))

    async def block(self, spec, args="", cls=("block",), parent=None):
        """Add a Block, the plain way."""
        parent = parent or self.page
        name = next(self._names)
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
    """The path of the PageRun of ``page``, once these are its Blocks, each alone."""

    alone = [{"kind": "block", "block": block} for block in blocks]

    def there():
        path = window.run_of(page)
        said = window.tree[path] if path else {}
        if said.get("arrangement.kind") == "list":
            return window.lists.get(path) == list(blocks) and path
        return said.get("arrangement.rows") == alone and path

    return await until(there, f"the blocks {blocks}")


async def drew(window, at, block, **values):
    """The path of the BlockRun of ``block``, once it drew these."""

    def there():
        path = window.run_of(block, at)
        return path and window.drawn(path) == values and path

    return await until(there, f"{values} of {block}")
