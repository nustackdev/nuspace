"""``nuspace.plane.on_children_change`` and ``follow_children``: a plane's membership, one child at a time.

The watch notifies with the child's id for a child added, linked,
transferred in or out, removed or restored, and for nothing else: a
rename, a move and a child's own slots wake nothing. ``follow_children``
starts one run per live child, then restarts only the child a notice names.
On sqlite, as the production stores.
"""

from __future__ import annotations

import asyncio

from _support import fixed

import nu
import nuspace
from nuspace.shapes import ROOT
from nuspace.utils.watch import follow_children


STORES = ("sqlite",)

SRC = "s"

cell = nuspace.Cell.from_id


async def do(store, term):
    return await store.run(nuspace.atomic(term))


async def made(store):
    await do(
        store,
        fixed.plane(ROOT, SRC, id="b", name="b") >> fixed.plane(ROOT, SRC, id="c", name="c"),
    )
    await do(
        store,
        fixed.cell("b", SRC, id="x", name="x")
        >> fixed.cell("b", SRC, id="y", name="y")
        >> fixed.plane("b", SRC, id="d", name="d"),
    )
    await asyncio.sleep(0.3)  # the notices of the writes above are delivered, before any watch


async def heard(store, plane, write) -> list:
    """The ids ``on_children_change(plane)`` notifies with while ``write`` lands."""
    got: list = []

    @nu.host(base=nu.lang.ScalarAction, mutates=frozenset({0}))
    def note(k):
        got.append(k)

    change = nuspace.atomic(nuspace.plane.on_children_change(plane))
    task = asyncio.create_task(store.run(nu.ReactEvery(change, lambda k: note(k))))
    await asyncio.sleep(0.2)
    await do(store, write)
    await asyncio.sleep(0.3)
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    return got


async def test_membership_ops_notify_with_the_child(store):
    await made(store)
    assert await heard(store, "b", fixed.cell("b", SRC, id="z", name="z")) == ["z"]
    assert await heard(store, "c", nuspace.cell.link(cell("x"), "c")) == ["x"]
    assert await heard(store, "b", nuspace.cell.remove(cell("y"))) == ["y"]
    assert await heard(store, "b", nuspace.cell.restore(cell("y"))) == ["y"]
    assert await heard(store, "b", nuspace.cell.transfer(cell("y"), "c")) == ["y"]
    assert await heard(store, "c", nuspace.cell.transfer(cell("d"), "c")) == ["d"]


async def test_a_rename_a_move_and_node_writes_notify_nothing(store):
    await made(store)
    assert await heard(store, "b", nuspace.cell.rename(cell("x"), "xx")) == []
    assert await heard(store, "b", nuspace.cell.move(cell("y"), before="x")) == []
    assert await heard(store, "b", nuspace.cell.set_prog("x", "t")) == []
    assert await heard(store, "b", nuspace.cell.set_icon("d", "emoji:x")) == []
    assert await heard(store, ROOT, fixed.cell("b", SRC, id="z", name="z")) == []


async def test_follow_children_runs_each_live_child_and_restarts_only_the_one_named(store):
    await made(store)
    await do(store, nuspace.cell.remove(cell("y")))
    await asyncio.sleep(0.3)
    starts: list = []

    @nu.host(base=nu.lang.ScalarAction, mutates=frozenset({0}))
    def started(k, live):
        starts.append((k, live))

    def body(child):
        return started(child, nuspace.atomic(nuspace.plane.has_child("b", child))) >> nu.Park()

    follow = follow_children("b", body, exclude_planes=True)
    task = asyncio.create_task(store.run(follow))
    await asyncio.sleep(0.3)
    assert starts == [("x", True)]
    await do(store, nuspace.cell.rename(cell("x"), "xx"))
    await do(store, fixed.plane("b", SRC, id="e", name="e"))
    await do(store, nuspace.cell.restore(cell("y")))
    await asyncio.sleep(0.3)
    await do(store, nuspace.cell.remove(cell("x")))
    await do(store, nuspace.cell.transfer(cell("y"), "c"))
    await asyncio.sleep(0.3)
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    # A child removed or transferred out has its run ended, and no body started for it.
    assert starts == [("x", True), ("y", True)]
