"""The store: what ``init_space`` makes of it, and what a new cell starts with."""

from __future__ import annotations

import random
import time

import pytest
from space_model import STORES

import nu
import nustd.kv as kv
from nuspace.cell import Cell, add, edit, make
from nuspace.errors import Exists, Refused
from nuspace.lang import is_slug
from nuspace.store import FORMAT, ROOT, Space, init_space, new_id, new_node


EMPTY = {
    "nodes": {ROOT: {"cls": [], "attributes": {}}},
    "entries": {ROOT: {"children": []}},
    "content": {},
    "indexes": {"parents": {}, "by_name": {ROOT: {"ids": {}}}, "by_spec": {}, "detached": {}},
}


@pytest.fixture
def drawn_again():
    """Starts the random numbers over, so the same ids are drawn as the last time."""
    state = random.getstate()
    yield lambda: random.seed(7)
    random.setstate(state)


# --- init_space ---


@pytest.mark.parametrize("store", STORES)
async def test_init_makes_a_root_with_nothing_in_it(open_store, store):
    with open_store(store) as space:
        before = time.time()
        await space.run(init_space())
        info = await space.run(kv.atomic(Space.info))
        assert await space.stored() == EMPTY
    assert info == {"format": FORMAT, "created_at": info["created_at"]}
    assert before <= info["created_at"] <= time.time()


async def test_init_again_changes_nothing(space, ids):
    await space.run(edit(ROOT, name="home", cls=["web"], attributes={"icon": "bot"}))
    info, stored = await space.run(kv.atomic(Space.info)), await space.stored()
    await space.run(init_space())
    assert await space.run(kv.atomic(Space.info)) == info
    assert await space.stored() == stored


@pytest.mark.parametrize("part", [Space.content, Space.indexes.by_spec, Space.indexes.detached])
async def test_init_makes_what_is_missing_and_keeps_the_rest(space, ids, part):
    stored = await space.stored()
    await space.run(kv.atomic(part.erase()))
    await space.run(init_space())
    assert await space.stored() == stored


async def test_init_that_breaks_anywhere_makes_nothing(traced):
    """The store breaks at the first call, then at the second, and so on to the last."""
    traced.trace(kv.atomic(Space.nodes.erase() >> Space.content.erase() >> Space.entries.erase()))
    for call in range(1, 1000):
        try:
            traced.trace(init_space(), break_at=call)
            break
        except Exception:
            assert not traced.written
    assert call > 5
    assert await traced.stored() == EMPTY


@pytest.mark.parametrize("store", ["sqlite", "lmdb"])
async def test_a_space_is_there_when_its_store_is_opened_again(open_store, store):
    if store not in STORES:
        pytest.skip(f"{store} is not installed")
    with open_store(store, "kept") as space:
        await space.run(init_space() >> add(ROOT, "team", cls=["web"]))
        stored = await space.stored()
    with open_store(store, "kept") as space:
        await space.run(init_space())
        assert await space.stored() == stored


@pytest.mark.parametrize("other", [FORMAT - 1, FORMAT + 1])
async def test_a_store_of_another_format_is_refused_and_left_alone(open_store, other):
    with open_store("memory") as space:
        await space.run(kv.atomic(Space.info.format.set(other)))
        reason = f"^the store has format {other}, this nuspace reads {FORMAT}$"
        with pytest.raises(Refused, match=reason):
            await space.run(init_space())
        assert await space.run(kv.atomic(Space.info)) == {"format": other}
        assert not await space.run(kv.atomic(Space.nodes.exists()))


async def test_a_program_that_is_not_given_the_space_can_not_reach_it():
    for term in (init_space(), Cell(ROOT).name, add(ROOT, "x")):
        with pytest.raises(LookupError, match="Space"):
            await nu.arun(term, nu.Context())


# --- new cells ---


async def test_a_new_node_is_empty_and_has_no_name(space):
    await space.run(kv.atomic(new_node("n1") >> Space.indexes.detached.set_item("n1", True)))
    assert await space.stored() == {
        "nodes": {**EMPTY["nodes"], "n1": {"cls": [], "attributes": {}}},
        "entries": {**EMPTY["entries"], "n1": {"children": []}},
        "content": {},
        "indexes": {
            "parents": {},
            "by_name": {ROOT: {"ids": {}}, "n1": {"ids": {}}},
            "by_spec": {},
            "detached": {"n1": True},
        },
    }


@pytest.mark.parametrize("op", [make, lambda **into: add(ROOT, "x", **into)], ids=["make", "add"])
async def test_a_cell_can_be_read_before_it_has_children(space, op):
    id = await space.made(op)
    for cell in (Cell.from_id(id), Cell.from_id(ROOT).at("/")):
        assert await space.run(cell.cls) == []
        assert await space.run(cell.attributes) == {}
    for term in (
        Space.entries[id].children.len(),
        Space.indexes.by_name[id].ids.len(),
        Space.nodes[id].attributes.len(),
        Space.nodes[id].cls.len(),
    ):
        assert await space.run(kv.atomic(term)) == 0
    assert await space.run(Cell.from_id(id).children().to_list()) == []


async def test_an_id_is_a_slug_and_no_two_are_the_same(space):
    await space.run(kv.atomic(nu.ForRangeDo(0, 200, lambda _: make())))
    made = set(await space.run(kv.atomic(Space.nodes))) - {ROOT}
    assert len(made) == 200
    assert all(map(is_slug, made))


async def test_an_id_that_is_taken_is_drawn_again(space, drawn_again):
    drawn_again()
    first = await space.made(make)
    drawn_again()
    assert await space.made(make) != first
    assert len((await space.stored())["nodes"]) == 3


async def test_a_new_cell_is_refused_when_every_id_drawn_is_taken(space, drawn_again):
    drawn_again()
    await space.run(kv.atomic(nu.ForRangeDo(0, 20, lambda _: make())))
    for op in (make(), add(ROOT, "x"), kv.atomic(new_id())):
        drawn_again()
        await space.refused(op, Exists, "^no free id found$")
