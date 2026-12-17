"""What wakes the kernel's watches: a body's one watch and ``run.wait``, by slot, not by row.

On sqlite, as the production stores: a commit notifies each key once.
"""

from __future__ import annotations

import asyncio

import pytest
from _support import fixed
from _support.made import MADE

import nu
import nuspace
from nuspace.kernel.body import _asked_change
from nuspace.shapes import EXIT_OK, ROOT, STATE_ENDED, Space


STORES = ("sqlite",)

PROG = "def out():\n    return nu.Noop()\n"


async def do(store, term):
    return await store.run(nuspace.atomic(term))


@pytest.fixture
async def runs(store):
    """A top-level Run of plane ``p`` and the child Run of its cell ``c``, both begun."""
    await do(store, fixed.plane(ROOT, PROG, id="p", name="p") >> fixed.cell("p", PROG, id="c"))
    r = await store.made(nuspace.atomic(nuspace.run.add(nuspace.Cell.from_id("p"), into=MADE)))
    await store.made(nuspace.atomic(nuspace.run.begin(r, version=1, ran="", into=MADE)))
    c = await store.made(nuspace.atomic(nuspace.run.ensure_child(r, "c", into=MADE)))
    await store.made(nuspace.atomic(nuspace.run.begin(c, version=1, ran="", into=MADE)))
    return r, c


async def _heard(store, change: nu.Nu, writes: list[nu.Nu]) -> int:
    """How many times ``change`` fires while ``writes`` land, one commit each."""
    heard = [0]

    @nu.host(base=nu.lang.ScalarAction, mutates=frozenset({0}))
    def count(k):
        heard[0] += 1

    watch = asyncio.create_task(
        store.run(nu.ReactEvery(nuspace.atomic(change), lambda k: count(k)))
    )
    await asyncio.sleep(0.2)
    for w in writes:
        await do(store, w)
    await asyncio.sleep(0.3)
    watch.cancel()
    await asyncio.gather(watch, return_exceptions=True)
    return heard[0]


def watch_of(r: str, c: str) -> nu.Nu:
    """The child body's one watch."""
    return _asked_change(Space.runs[c], Space.runs[r])


async def test_an_output_flush_or_a_restart_wakes_no_child_body(store, runs):
    r, c = runs
    row, up = Space.runs[c], Space.runs[r]
    quiet = [
        up.out.extend([[0.0, "stdout", "x"]]),
        row.out.extend([[0.0, "stdout", "y"]]),
        row.version.set(2),
        up.carrier.set({"pid": 1}),
        # A restart needs no watch: the manager cancels the body.
        nuspace.run.restart(c),
    ]
    assert await _heard(store, watch_of(r, c), quiet) == 0


@pytest.mark.parametrize("slot", ["own interrupt", "own stop", "parent interrupt", "parent end"])
async def test_each_ask_wakes_a_child_body_once(store, runs, slot):
    r, c = runs
    asks = {
        "own interrupt": nuspace.run.interrupt(c),
        "own stop": nuspace.run.stop(c),
        "parent interrupt": nuspace.run.interrupt(r),
        "parent end": Space.runs[r].state.set(STATE_ENDED),
    }
    assert await _heard(store, watch_of(r, c), [asks[slot]]) == 1


async def test_wait_sits_through_output_an_interrupt_and_a_restart_and_returns_on_the_end(
    store, runs
):
    r, _ = runs
    waiting = asyncio.create_task(store.run(nuspace.bracketed(nuspace.run.wait(r))))
    await asyncio.sleep(0.2)
    await do(store, Space.runs[r].out.extend([[0.0, "stdout", "x"]]))
    await do(store, nuspace.run.interrupt(r))
    first = await store.read(Space.runs[r].attempt)
    await do(store, nuspace.run.restart(r) >> nuspace.run.end(r, first, EXIT_OK))
    await asyncio.sleep(0.3)
    assert not waiting.done()
    token = await store.read(Space.runs[r].token)
    again = await store.made(nuspace.atomic(nuspace.run.begin(r, version=1, ran=token, into=MADE)))
    await do(store, nuspace.run.end(r, again, EXIT_OK))
    await asyncio.wait_for(waiting, 5)
