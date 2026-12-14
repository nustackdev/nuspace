"""The child planes index and the live counts: a plane's live child planes, in sibling order.

``Space.indexes.child_planes[p].ids`` mirrors the live plane-kind entries of
``Space.entries[p].children`` in their order. A plane added, moved,
transferred, removed or restored writes it; a cell's ops leave it.
``Children.cell_count`` and ``.plane_count`` count the live entries.
``nuspace.plane.child_planes`` reads the index, and walks the entries in a
space not kept yet (no ``cell_count`` on root).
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
    """The live plane-kind entries of ``p``, in order: what the index must hold."""
    kids = Space.entries[p].children

    def live_plane(n):
        return (Space.nodes[nu.Str(n)].kind == PLANE).and_(
            kids[nu.Str(n)].removed_at.exists().not_()
        )

    return await store.read(nu.list(kids.keys()).iter().filter(live_plane).to_list())


async def unkept(store):
    """The space as one made before the kept index and counts: root's ``cell_count`` gone."""
    await do(store, Space.entries[ROOT].cell_count.erase())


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


async def test_a_plane_placed_next_to_a_cell_finds_its_neighbour_plane(store):
    await made(store)
    move = lambda pid, **at: nuspace.cell.move(nuspace.Cell.from_id(pid), **at)  # noqa: E731
    await do(store, cell("c0", before="c1"))
    await do(store, move("b", before="c1"))
    assert await indexed(store) == ["b", "a"]
    await do(store, move("b", after="a"))
    assert await indexed(store) == ["a", "b"]
    await do(store, move("b", before="c3"))
    assert await indexed(store) == ["a", "b"]
    assert await indexed(store) == await planes_by_walk(store)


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


async def test_a_removed_plane_leaves_the_index_and_its_restore_puts_it_back_in_place(store):
    await made(store)
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("a")))
    assert await indexed(store) == ["b"]
    assert await store.read(nuspace.plane.child_planes("p")) == ["b"]
    await do(store, plane("z", before="c1"))
    await do(store, nuspace.cell.restore(nuspace.Cell.from_id("a")))
    assert await store.read(nuspace.plane.child_planes("p")) == ["z", "a", "b"]
    assert await store.read(nuspace.plane.counts("p")) == {"cells": 4, "planes": 3}


async def test_counts_follow_every_entry_op(store):
    await made(store)
    counts = nuspace.plane.counts("p")
    assert await store.read(counts) == {"cells": 4, "planes": 2}
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("c1")))
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("a")))
    assert await store.read(counts) == {"cells": 3, "planes": 1}
    await do(store, nuspace.cell.restore(nuspace.Cell.from_id("c1")))
    await do(store, fixed.plane(ROOT, SRC, id="q", name="q"))
    await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("c2"), "q"))
    await do(store, nuspace.cell.link(nuspace.Cell.from_id("c3"), "q"))
    await do(store, nuspace.cell.rename(nuspace.Cell.from_id("c4"), "c4b"))
    await do(store, nuspace.cell.move(nuspace.Cell.from_id("c4"), before="c1"))
    assert await store.read(counts) == {"cells": 3, "planes": 1}
    assert await store.read(nuspace.plane.counts("q")) == {"cells": 2, "planes": 0}
    assert await store.read(nuspace.plane.counts(ROOT)) == {"cells": 0, "planes": 2}


async def test_child_planes_walks_a_space_not_kept_yet(store):
    await made(store)
    await unkept(store)
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("a")))
    await do(store, plane("late"))
    assert await indexed(store) == ["a", "b"]
    assert await store.read(nuspace.plane.child_planes("p")) == ["b", "late"]


async def test_children_without_planes_reads_the_index_or_walks_in_a_space_not_kept(store):
    await made(store)
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("c2")))
    cells = nuspace.plane.children("p", exclude_planes=True)
    assert await store.read(cells) == ["c1", "c3", "c4"]
    await unkept(store)
    assert await store.read(cells) == ["c1", "c3", "c4"]


async def test_children_reads_a_window_in_plane_order(store):
    await made(store)
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("c2")))
    kids = nuspace.plane.children
    assert await store.read(kids("p", limit=3)) == ["c1", "a", "c3"]
    assert await store.read(kids("p", after="a", limit=3)) == ["c3", "b", "c4"]
    assert await store.read(kids("p", before="c4", limit=2)) == ["c3", "b"]
    assert await store.read(kids("p", before="b", limit=3, exclude_planes=True)) == ["c1", "c3"]


async def test_a_window_reads_on_past_removed_entries(store):
    await made(store)
    for gone in ("c1", "a", "c2"):
        await do(store, nuspace.cell.remove(nuspace.Cell.from_id(gone)))
    kids = nuspace.plane.children
    # The first page read holds removed entries only: the window reads on.
    assert await store.read(kids("p", limit=3)) == ["c3", "b", "c4"]
    assert await store.read(kids("p", limit=1)) == ["c3"]
    assert await store.read(kids("p", after="c1", limit=2)) == ["c3", "b"]
    assert await store.read(kids("p", before="c3", limit=2)) == []
    assert await store.read(kids("p", before="c4", limit=5)) == ["c3", "b"]
    assert await store.read(kids("p", limit=2, exclude_planes=True)) == ["c3", "c4"]
    assert await store.read(kids("p", after="c4", limit=2)) == []


async def test_a_plane_restored_between_two_cells_walks_to_the_next_plane(store):
    await made(store)
    await do(store, cell("c5"))
    for gone in ("a", "b"):
        await do(store, nuspace.cell.remove(nuspace.Cell.from_id(gone)))
    await do(store, plane("z", after="c5"))
    # b sits between c3 and c4, the next plane past it is z.
    await do(store, nuspace.cell.restore(nuspace.Cell.from_id("b")))
    assert await indexed(store) == ["b", "z"]
    # a sits between c1 and c2, the next plane past it is b.
    await do(store, nuspace.cell.restore(nuspace.Cell.from_id("a")))
    assert await indexed(store) == ["a", "b", "z"]
    assert await indexed(store) == await planes_by_walk(store)


async def test_a_plane_transferred_between_two_kept_planes_moves_both_counts(store):
    await made(store)
    await do(store, plane("q", parent=ROOT))
    await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("a"), "q"))
    assert await store.read(nuspace.plane.counts("p")) == {"cells": 4, "planes": 1}
    assert await store.read(nuspace.plane.counts("q")) == {"cells": 0, "planes": 1}
    await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("a"), "p", before="c1"))
    assert await store.read(nuspace.plane.counts("p")) == {"cells": 4, "planes": 2}
    assert await store.read(nuspace.plane.counts("q")) == {"cells": 0, "planes": 0}


async def test_counts_walk_a_space_not_kept_yet(store):
    await made(store)
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("c2")))
    await unkept(store)
    assert await store.read(nuspace.plane.counts("p")) == {"cells": 3, "planes": 2}


async def test_has_child_reads_one_entry(store):
    await made(store)
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("c2")))
    has = nuspace.plane.has_child
    assert await store.read(has("p", "c1"))
    assert not await store.read(has("p", "c2"))
    assert not await store.read(has("p", "nowhere"))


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
            listed = await store.read(cells)
            assert listed == await cells_by_walk(store, c), (step, op, c)
            counts = {"cells": len(listed), "planes": len(await indexed(store, c))}
            assert await store.read(nuspace.plane.counts(c)) == counts, (step, op, c)
