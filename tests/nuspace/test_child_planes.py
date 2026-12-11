"""The child planes index: a plane's child planes, live and removed, in sibling order.

``Space.indexes.child_planes[p].ids`` mirrors the plane-kind entries of
``Space.entries[p].children`` in their order. Only a plane added, moved or
transferred writes it; a cell's ops and remove and restore leave it.
``nuspace.plane.child_planes`` reads it, skipping removed ones, and walks
the entries in a space that has no index yet.
"""

from __future__ import annotations

import random

from _support import fixed

import nu
import nuspace
from nuspace.errors import NuspaceError
from nuspace.shapes import PLANE, ROOT, Space
from nuspace.utils import keys_of


STORES = ("memory", "sqlite")

SRC = "s"

idx = Space.indexes.child_planes


async def do(store, term):
    return await store.run(nuspace.atomic(term))


def plane(pid, parent="p", **kw):
    return fixed.plane(parent, SRC, id=pid, name=pid, **kw)


def cell(cid, parent="p", **kw):
    return fixed.cell(parent, SRC, id=cid, name=cid, **kw)


async def indexed(store, p="p") -> list:
    return await store.read(keys_of(idx[p].ids))


async def planes_by_walk(store, p="p") -> list:
    """The plane-kind entries of ``p``, live and removed, in order: what the index must hold."""
    kids = Space.entries[p].children
    return await store.read(
        nu.list(kids.keys()).iter().filter(lambda n: Space.nodes[nu.Str(n)].kind == PLANE).to_list()
    )


async def cells_by_walk(store, p="p") -> list:
    """The live cell-kind entries of ``p``, in order: what ``children(exclude_planes=True)`` must give."""
    kids = Space.entries[p].children

    def live_cell(n):
        return (Space.nodes[nu.Str(n)].kind != PLANE).and_(
            kids[nu.Str(n)].removed_at.exists().not_()
        )

    return await store.read(nu.list(kids.keys()).iter().filter(live_cell).to_list())


async def made(store):
    await do(store, fixed.plane(ROOT, SRC, id="p", name="p"))
    await do(
        store, cell("c1") >> plane("a") >> cell("c2") >> cell("c3") >> plane("b") >> cell("c4")
    )


async def test_a_fresh_space_and_a_new_plane_have_an_empty_index(store):
    assert await store.read(idx.exists())
    assert await indexed(store, ROOT) == []
    await do(store, fixed.plane(ROOT, SRC, id="p", name="p"))
    assert await indexed(store, ROOT) == ["p"]
    assert await indexed(store) == []


async def test_add_places_a_plane_among_the_planes_in_sibling_order(store):
    await made(store)
    assert await indexed(store) == ["a", "b"]
    await do(store, plane("end"))
    await do(store, plane("pre", before="a"))
    await do(store, plane("mid", after="a"))
    await do(store, plane("byc3", before="c3"))
    await do(store, plane("afc4", after="c4"))
    await do(store, plane("afc1", after="c1"))
    assert await indexed(store) == await planes_by_walk(store)
    assert await indexed(store) == ["afc1", "pre", "a", "mid", "byc3", "b", "afc4", "end"]


async def test_a_cell_op_leaves_the_index_alone(store):
    await made(store)
    await do(store, cell("c5", before="a"))
    await do(store, nuspace.cell.move(nuspace.Cell.from_id("c1"), after="b"))
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("c2")))
    await do(store, nuspace.cell.restore(nuspace.Cell.from_id("c2")))
    await do(store, fixed.plane(ROOT, SRC, id="q", name="q"))
    await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("c3"), "q"))
    assert await indexed(store) == ["a", "b"]


async def test_move_reorders_a_plane_among_planes_and_cells(store):
    await made(store)
    move = lambda pid, **at: nuspace.cell.move(nuspace.Cell.from_id(pid), **at)  # noqa: E731
    await do(store, move("b", before="a"))
    assert await indexed(store) == ["b", "a"]
    await do(store, move("b", after="c4"))
    assert await indexed(store) == ["a", "b"]
    await do(store, move("b", before="c1"))
    assert await indexed(store) == ["b", "a"]
    await do(store, move("b"))
    assert await indexed(store) == ["a", "b"]
    assert await indexed(store) == await planes_by_walk(store)


async def test_transfer_takes_a_plane_out_of_one_index_into_the_other(store):
    await made(store)
    await do(store, plane("q", parent=ROOT) >> plane("q1", parent="q") >> cell("qc", parent="q"))
    await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("a"), "q", before="qc"))
    assert await indexed(store) == ["b"]
    assert await indexed(store, "q") == ["q1", "a"]
    await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("q1"), "p", after="c1"))
    assert await indexed(store, "q") == ["a"]
    assert await indexed(store) == ["q1", "b"]


async def test_removed_planes_stay_indexed_and_the_read_skips_them(store):
    await made(store)
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("a")))
    assert await indexed(store) == ["a", "b"]
    assert await store.read(nuspace.plane.child_planes("p")) == ["b"]
    await do(store, nuspace.cell.restore(nuspace.Cell.from_id("a")))
    assert await store.read(nuspace.plane.child_planes("p")) == ["a", "b"]


async def test_child_planes_walks_a_space_with_no_index(store):
    await made(store)
    await do(store, idx.erase())
    assert await store.read(nuspace.plane.child_planes("p")) == ["a", "b"]
    await do(store, plane("late"))
    assert not await store.read(idx.exists())
    assert await store.read(nuspace.plane.child_planes("p")) == ["a", "b", "late"]


async def test_children_without_planes_reads_the_index_or_walks_with_none(store):
    await made(store)
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("c2")))
    cells = nuspace.plane.children("p", exclude_planes=True)
    assert await store.read(cells) == ["c1", "c3", "c4"]
    await do(store, idx.erase())
    assert await store.read(cells) == ["c1", "c3", "c4"]


async def test_a_random_run_of_ops_keeps_every_index_equal_to_the_entries(store):
    rnd = random.Random(202)  # noqa: S311 - a seeded op sequence, not a secret
    await do(store, fixed.plane(ROOT, SRC, id="p", name="p"))
    await do(store, fixed.plane(ROOT, SRC, id="q", name="q"))
    containers = ["p", "q"]
    for step in range(200):
        where = rnd.choice(containers)
        kids = await store.read(nu.list(Space.entries[where].children.keys()))
        live = [
            k
            for k in kids
            if not await store.read(Space.entries[where].children[k].removed_at.exists())
        ]
        op = rnd.choice(["cell", "plane", "move", "transfer", "remove", "restore"])
        at = {}
        if live and rnd.random() < 0.6:
            at = {rnd.choice(["before", "after"]): rnd.choice(live)}
        new = f"n{step}"
        try:
            if op == "cell":
                await do(store, cell(new, parent=where, **at))
            elif op == "plane":
                await do(store, plane(new, parent=where, **at))
                containers.append(new)
            elif op == "move" and live:
                pick = rnd.choice(live)
                if pick in at.values():
                    at = {}
                await do(store, nuspace.cell.move(nuspace.Cell.from_entry(where, pick), **at))
            elif op == "transfer" and live:
                pick = rnd.choice(live)
                to = rnd.choice([c for c in containers if c != where])
                await do(store, nuspace.cell.transfer(nuspace.Cell.from_entry(where, pick), to))
            elif op == "remove" and live:
                await do(
                    store, nuspace.cell.remove(nuspace.Cell.from_entry(where, rnd.choice(live)))
                )
            elif op == "restore":
                gone = [k for k in kids if k not in live]
                if gone:
                    await do(
                        store,
                        nuspace.cell.restore(nuspace.Cell.from_entry(where, rnd.choice(gone))),
                    )
        except NuspaceError:
            pass  # a cycle, a removed target, a taken name: refused, nothing written
        for c in containers:
            assert await indexed(store, c) == await planes_by_walk(store, c), (step, op, c)
            cells = nuspace.plane.children(c, exclude_planes=True)
            assert await store.read(cells) == await cells_by_walk(store, c), (step, op, c)
