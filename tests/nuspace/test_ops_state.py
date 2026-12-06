"""``nuspace.cell.clear_state``: one node's state wiped, plane or cell, root (the space's) included."""

from __future__ import annotations

import pytest
from _support import fixed
from _support.contents import NoteContent

import nu
import nuspace
import nustd.kv
from nuspace import Cell
from nuspace.errors import Missing
from nuspace.shapes import ROOT, State
from nuspace.shapes.content import entries


STORES = ("memory", "sqlite")


class Counter(nu.Shape):
    value = nustd.kv.IntRef.slot()


async def do(store, term):
    return await store.run(nuspace.atomic(term))


@pytest.fixture
async def kept(store):
    """Plane ``/p`` with cells ``c1``, ``c2``; each node and root holding a slot and a note."""
    await do(
        store,
        fixed.plane(ROOT, "s", id="p", name="p")
        >> fixed.cell("p", "s", id="c1", name="c1")
        >> fixed.cell("p", "s", id="c2", name="c2"),
    )
    writes = [
        Cell.from_path("/").state(Counter).value.set(9),
        Cell.from_path("/").entity(NoteContent)["n"].body.set("s"),
    ]
    for cell in (Cell.from_id("c1"), Cell.from_id("c2"), Cell.from_id("p")):
        writes += [cell.state(Counter).value.set(1), cell.entity(NoteContent)["n"].body.set("x")]
    await do(store, nu.Sequential(*writes))
    return store


async def held(store, cell):
    """The cell's slot and note, its id resolved once."""

    def both(id: nu.ObjectRef) -> nu.Nu:
        return nu.List.of(
            Counter.value.with_parent(State.nodes[id]).fallback(0),
            entries(NoteContent, id)["n"].body.fallback(""),
        )

    return await store.read(nu.let(both, id=cell.id))


async def test_clear_state_of_a_cell_wipes_its_slots_and_items_only(kept):
    store = kept
    await do(store, nuspace.cell.clear_state("c1"))
    assert await held(store, Cell.from_id("c1")) == [0, ""]
    assert await held(store, Cell.from_id("c2")) == [1, "x"]
    assert await held(store, Cell.from_id("p")) == [1, "x"]
    # A cleared cell starts over: it writes as on a first run.
    await do(store, Cell.from_id("c1").state(Counter).value.set(5))
    assert await held(store, Cell.from_id("c1")) == [5, ""]


async def test_clear_state_of_a_plane_leaves_its_cells_state(kept):
    store = kept
    await do(store, nuspace.cell.clear_state(Cell.from_path("/p").id))
    assert await held(store, Cell.from_id("p")) == [0, ""]
    assert await held(store, Cell.from_id("c1")) == [1, "x"]


async def test_clear_state_of_root_empties_the_spaces_state(kept):
    store = kept
    await do(store, nuspace.cell.clear_state(Cell.from_path("/").id))
    assert await held(store, Cell.from_path("/")) == [0, ""]
    assert await store.read(State.nodes[ROOT].exists()) is False
    assert await held(store, Cell.from_id("c1")) == [1, "x"]
    assert await held(store, Cell.from_id("p")) == [1, "x"]


async def test_clear_state_raises_on_a_missing_node_and_works_on_a_removed_one(kept):
    store = kept
    with pytest.raises(Missing):
        await do(store, nuspace.cell.clear_state("nope"))
    await do(store, nuspace.cell.remove(Cell.from_id("c2")))
    await do(store, nuspace.cell.clear_state("c2"))
    assert await held(store, Cell.from_id("c2")) == [0, ""]
