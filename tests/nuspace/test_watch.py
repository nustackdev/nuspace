"""``follow_chain``: a pass whenever an entry or the parents of a node along a chain change.

Planes ``a > b > c`` under root, followed on ``c``'s chain. Each hop's entry
(name, removal, transfer out) and each node's parents wake one pass; a
sibling's write, a reorder and a node's own slots wake none. A transfer
moves the chain: the watch follows the new one and drops the old.
"""

from __future__ import annotations

import asyncio

import pytest
from _support import fixed
from _support.made import MADE

import nu
import nuspace
from nuspace.shapes import ROOT, Space
from nuspace.utils.tree import chain_of, chain_through
from nuspace.utils.watch import follow_chain


STORES = ("memory", "sqlite")

SRC = "s"

#: How long a pass gets to land, or to (wrongly) land.
SETTLE = 0.25


async def do(store, term):
    return await store.run(nuspace.atomic(term))


def cell(cid):
    return nuspace.Cell.from_id(cid)


class Passes:
    """A count of passes, read by the test."""

    def __init__(self) -> None:
        self.n = 0

    def body(self) -> nu.Nu:
        @nu.host(base=nu.lang.ScalarAction, mutates=frozenset({0}))
        def passed(_):
            self.n += 1

        return passed(0)


@pytest.fixture
async def chain(store):
    await do(store, fixed.plane(ROOT, SRC, id="a", name="a"))
    await do(store, fixed.plane("a", SRC, id="b", name="b"))
    await do(store, fixed.plane("b", SRC, id="c", name="c"))
    await do(store, fixed.plane(ROOT, SRC, id="z", name="z"))
    await do(store, fixed.cell("b", SRC, id="x", name="x"))
    return store


async def follow(store, term):
    task = asyncio.create_task(store.run(term))
    await asyncio.sleep(SETTLE)
    return task


async def stop(task):
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)


async def wakes(store, passes, term) -> int:
    before = passes.n
    await do(store, term)
    await asyncio.sleep(SETTLE)
    return passes.n - before


async def test_a_pass_at_start_and_one_per_hop_change(chain):
    passes = Passes()
    task = await follow(chain, follow_chain(chain_of("c"), passes.body()))
    try:
        assert passes.n == 1
        assert await wakes(chain, passes, nuspace.cell.rename(cell("b"), "bb")) == 1
        assert await wakes(chain, passes, nuspace.cell.rename(cell("c"), "cc")) == 1
        assert await wakes(chain, passes, nuspace.cell.remove(cell("a"))) == 1
        assert await wakes(chain, passes, nuspace.cell.restore(cell("a"))) == 1
    finally:
        await stop(task)


async def test_siblings_reorders_and_node_slots_wake_nothing(chain):
    passes = Passes()
    task = await follow(chain, follow_chain(chain_of("c"), passes.body()))
    try:
        assert await wakes(chain, passes, fixed.cell("b", SRC, id="y", name="y")) == 0
        assert await wakes(chain, passes, nuspace.cell.rename(cell("x"), "xx")) == 0
        assert await wakes(chain, passes, nuspace.cell.move(cell("c"), before="x")) == 0
        assert await wakes(chain, passes, nuspace.cell.set_meta("c", {"k": 1})) == 0
        assert await wakes(chain, passes, nuspace.cell.rename(cell("z"), "zz")) == 0
    finally:
        await stop(task)


async def test_a_transfer_moves_the_watch_to_the_new_chain(chain):
    passes = Passes()
    task = await follow(chain, follow_chain(chain_of("c"), passes.body()))
    try:
        assert await wakes(chain, passes, nuspace.cell.transfer(cell("b"), "z")) >= 1
        assert await wakes(chain, passes, nuspace.cell.rename(cell("a"), "aa")) == 0
        assert await wakes(chain, passes, nuspace.cell.rename(cell("z"), "zz")) == 1
    finally:
        await stop(task)


async def test_root_alone_passes_once(chain):
    passes = Passes()
    task = await follow(chain, follow_chain(nu.List.of(ROOT), passes.body()))
    try:
        assert passes.n == 1
        assert await wakes(chain, passes, nuspace.cell.rename(cell("a"), "aa")) == 0
    finally:
        await stop(task)


async def test_also_follows_a_chain_derived_from_a_stored_part_rewritten_by_hand(chain):
    run = await chain.made(nuspace.atomic(nuspace.run.add(cell("c"), into=MADE)))
    stored = Space.runs[run].parent
    derived = chain_through(stored, Space.runs[run].node)
    await asyncio.sleep(SETTLE)  # the add's own notifications land before the watch binds
    passes = Passes()
    term = follow_chain(derived, passes.body(), also=stored.on_change())
    task = await follow(chain, term)
    try:
        assert passes.n == 1
        assert await wakes(chain, passes, stored.set("z")) == 1
        assert await wakes(chain, passes, nuspace.cell.rename(cell("b"), "bb")) == 0
        assert await wakes(chain, passes, nuspace.cell.rename(cell("z"), "zz")) == 1
    finally:
        await stop(task)
