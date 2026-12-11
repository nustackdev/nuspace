"""``Children.modified_at``: the stamp of a plane's relation to its children.

Every op that writes a plane's entries stamps that plane's
``Space.entries[p].modified_at``, and only that plane's: add, link, move,
transfer (both planes), rename, remove, restore. A write to a node's own
slots stamps none. Root's stamp is made at init, a plane's own at its add.
"""

from __future__ import annotations

import asyncio

from _support import fixed

import nuspace
from nuspace.shapes import ROOT, Space


STORES = ("memory", "sqlite")

SRC = "s"

#: Every plane the tests make, root included: a stamp moving anywhere else is a bystander's.
PLANES = (ROOT, "a", "b", "c")


async def do(store, term):
    return await store.run(nuspace.atomic(term))


async def stamps(store) -> dict:
    return {p: await store.read(Space.entries[p].modified_at.fallback(None)) for p in PLANES}


async def moved(store, term) -> set:
    """The planes whose ``Children.modified_at`` ``term`` moved."""
    before = await stamps(store)
    await asyncio.sleep(0.002)
    await do(store, term)
    after = await stamps(store)
    return {p for p in PLANES if after[p] != before[p]}


async def made(store):
    await do(store, fixed.plane(ROOT, SRC, id="a", name="a"))
    await do(store, fixed.plane("a", SRC, id="b", name="b"))
    await do(store, fixed.plane(ROOT, SRC, id="c", name="c"))
    await do(
        store, fixed.cell("b", SRC, id="x", name="x") >> fixed.cell("b", SRC, id="y", name="y")
    )


async def test_root_and_a_new_plane_start_stamped(store):
    assert isinstance(await store.read(Space.entries[ROOT].modified_at), float)
    await do(store, fixed.plane(ROOT, SRC, id="a", name="a"))
    node = await store.read(Space.nodes["a"].created_at)
    assert await store.read(Space.entries["a"].modified_at) == node


async def test_each_entry_op_stamps_its_own_plane_only(store):
    await made(store)
    cell = nuspace.Cell.from_id
    assert await moved(store, fixed.cell("b", SRC, id="z", name="z")) == {"b"}
    assert await moved(store, fixed.plane("b", SRC, id="d", name="d")) == {"b"}
    assert await moved(store, nuspace.cell.link(cell("x"), "c")) == {"c"}
    assert await moved(store, nuspace.cell.move(cell("y"), before="x")) == {"b"}
    assert await moved(store, nuspace.cell.rename(cell("y"), "yy")) == {"b"}
    assert await moved(store, nuspace.cell.remove(cell("y"))) == {"b"}
    assert await moved(store, nuspace.cell.restore(cell("y"))) == {"b"}
    assert await moved(store, nuspace.cell.transfer(cell("y"), "c")) == {"b", "c"}
    assert await moved(store, nuspace.cell.transfer(cell("b"), "c")) == {"a", "c"}


async def test_node_writes_stamp_no_plane(store):
    await made(store)
    assert await moved(store, nuspace.cell.set_prog("x", "t")) == set()
    assert await moved(store, nuspace.cell.set_meta("x", {"k": 1})) == set()
    assert await moved(store, nuspace.cell.set_icon("b", "emoji:x")) == set()
    assert await moved(store, nuspace.cell.set_classes("b", ["web"])) == set()
