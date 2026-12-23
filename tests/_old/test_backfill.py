"""``stores.backfill``: a space made before the kept child planes index and live counts gets both.

An older space is made here by erasing what the ops wrote: the counts, and
for the oldest spaces the index as well. The backfill writes them back as
the ops would have, live planes only, in one commit, once: root's
``cell_count`` is its gate.
"""

from __future__ import annotations

from _support import fixed

import nuspace
from nuspace.shapes import ROOT, Space
from nuspace.shapes.stores import backfill
from nuspace.utils import keys_of


STORES = ("memory", "sqlite")

SRC = "s"

PLANES = (ROOT, "p", "a", "b", "q")

idx = Space.indexes.child_planes


async def do(store, term):
    return await store.run(nuspace.atomic(term))


async def made(store):
    await do(
        store, fixed.plane(ROOT, SRC, id="p", name="p") >> fixed.plane(ROOT, SRC, id="q", name="q")
    )
    await do(
        store,
        fixed.cell("p", SRC, id="c1", name="c1")
        >> fixed.plane("p", SRC, id="a", name="a")
        >> fixed.cell("p", SRC, id="c2", name="c2")
        >> fixed.plane("p", SRC, id="b", name="b"),
    )
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("a")))


async def kept(store) -> dict:
    return {
        p: (await store.read(keys_of(idx[p].ids)), await store.read(nuspace.plane.counts(p)))
        for p in PLANES
    }


async def aged(store, *, index: bool):
    """The space as an older nuspace left it: no counts; with ``index``, no index either.

    A space indexed before removals left the index kept removed planes: one is put back.
    """
    for p in PLANES:
        await do(store, Space.entries[p].cell_count.erase() >> Space.entries[p].plane_count.erase())
    if index:
        await do(store, idx.erase())
    else:
        await do(store, idx["p"].ids.insert_before("b", "a"))


async def test_backfill_writes_the_index_and_the_counts_an_older_space_lacks(store):
    await made(store)
    wanted = await kept(store)
    assert wanted["p"] == (["b"], {"cells": 2, "planes": 1})
    for index in (True, False):
        await aged(store, index=index)
        await do(store, backfill())
        assert await kept(store) == wanted


async def test_backfill_runs_once(store):
    await made(store)
    await do(store, idx["p"].ids.del_item("b"))
    await do(store, backfill())
    assert await store.read(keys_of(idx["p"].ids)) == []


async def test_backfill_tags_web_the_planes_that_drew_and_only_them(store):
    """The viewer is picked by the ``web`` class now: a plane whose prog or a live cell drew gets it."""
    ui = {"fabrics": ["ui"], "skip_validation": True}
    await do(
        store,
        fixed.plane(ROOT, SRC, id="drawn", name="drawn")
        >> fixed.plane(ROOT, SRC, id="itself", name="itself", **ui)
        >> fixed.plane(ROOT, SRC, id="headless", name="headless")
        >> fixed.plane(ROOT, SRC, id="gone", name="gone")
        >> fixed.plane(ROOT, SRC, id="kept", name="kept", classes=["board", "web"]),
    )
    await do(
        store,
        fixed.cell("drawn", SRC, id="d1", name="d1")
        >> fixed.cell("drawn", SRC, id="d2", name="d2", **ui)
        >> fixed.cell("headless", SRC, id="h1", name="h1")
        >> fixed.cell("gone", SRC, id="g1", name="g1", **ui)
        >> fixed.cell("kept", SRC, id="k1", name="k1", **ui),
    )
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("g1")))
    await do(store, idx.erase() >> Space.entries[ROOT].cell_count.erase())
    await do(store, backfill())

    async def classes(p):
        return await store.read(Space.nodes[p].classes)

    assert await classes("drawn") == ["web"]
    assert await classes("itself") == ["web"]
    assert await classes("headless") == []
    assert await classes("gone") == []
    assert await classes("kept") == ["board", "web"]
    assert await classes(ROOT) == []
