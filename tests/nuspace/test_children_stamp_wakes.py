"""One op wakes a ``Children.modified_at`` watcher once per plane it stamps.

On sqlite, as the production stores: a commit notifies each key once. The
in memory navigator notifies a key once per write, so it is left out.
"""

from __future__ import annotations

import asyncio

from _support import fixed

import nu
import nuspace
from nuspace.shapes import ROOT, Space


STORES = ("sqlite",)

SRC = "s"


async def do(store, term):
    return await store.run(nuspace.atomic(term))


async def test_an_op_wakes_a_stamp_watcher_once_per_plane_it_stamps(store):
    await do(
        store, fixed.plane(ROOT, SRC, id="b", name="b") >> fixed.plane(ROOT, SRC, id="c", name="c")
    )
    await do(store, fixed.cell("b", SRC, id="y", name="y"))
    heard: dict[str, int] = {"b": 0, "c": 0}

    def counter(p):
        @nu.host(base=nu.lang.ScalarAction, mutates=frozenset({0}))
        def count(k):
            heard[p] += 1

        change = nuspace.atomic(Space.entries[p].modified_at.on_change())
        return nu.ReactEvery(change, lambda k: count(k))

    watch = asyncio.create_task(store.run(nu.Race(counter("b"), counter("c"))))
    await asyncio.sleep(0.2)
    await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("y"), "c", name="y2"))
    await asyncio.sleep(0.3)
    watch.cancel()
    await asyncio.gather(watch, return_exceptions=True)
    assert heard == {"b": 1, "c": 1}
