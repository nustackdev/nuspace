"""What wakes the kernel's watches: an exec body's ask watch and ``run.wait``, by slot, not by row.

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
from nuspace.shapes import EXIT_OK, ROOT, Space


STORES = ("sqlite",)

PROG = "def out():\n    return nu.Noop()\n"


async def do(store, term):
    return await store.run(nuspace.atomic(term))


@pytest.fixture
async def run(store):
    """A run of plane ``p`` (cell ``c``) with an exec row for ``c``, begun."""
    await do(store, fixed.plane(ROOT, PROG, id="p", name="p") >> fixed.cell("p", PROG, id="c"))
    r = await store.made(nuspace.atomic(nuspace.run.add(nuspace.Cell.from_id("p"), into=MADE)))
    await do(store, nuspace.run.start(r))
    begun = nuspace.execs.begin(r, "c", [ROOT, "p", "c"], version=1, ran="", into=MADE)
    await store.made(nuspace.atomic(begun))
    return r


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


async def test_an_output_flush_wakes_no_exec_body(store, run):
    row, rows = Space.execs[run].cells["c"], Space.runs[run]
    flushes = [
        rows.out.extend([[0.0, "stdout", "x"]]),
        row.out.extend([[0.0, "stdout", "y"]]),
        row.version.set(2),
        rows.carrier.set({"pid": 1}),
    ]
    assert await _heard(store, _asked_change(nu.Str(run), nu.Str("c")), flushes) == 0


@pytest.mark.parametrize("slot", ["exec interrupt", "exec stop", "run interrupt", "run end"])
async def test_each_ask_wakes_an_exec_body_once(store, run, slot):
    asks = {
        "exec interrupt": nuspace.execs.interrupt(run, "c"),
        "exec stop": Space.execs[run].cells["c"].stopped_at.set(1.0),
        "run interrupt": nuspace.run.interrupt(run),
        "run end": Space.runs[run].ended_at.set(1.0),
    }
    assert await _heard(store, _asked_change(nu.Str(run), nu.Str("c")), [asks[slot]]) == 1


async def test_wait_sits_through_output_and_an_interrupt_and_returns_on_the_end(store, run):
    waiting = asyncio.create_task(store.run(nuspace.bracketed(nuspace.run.wait(run))))
    await asyncio.sleep(0.2)
    await do(store, Space.runs[run].out.extend([[0.0, "stdout", "x"]]))
    await do(store, nuspace.run.interrupt(run))
    await asyncio.sleep(0.3)
    assert not waiting.done()
    await do(store, nuspace.run.end(run, EXIT_OK))
    await asyncio.wait_for(waiting, 5)
