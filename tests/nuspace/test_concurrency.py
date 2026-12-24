"""Many writers on one sqlite store: as tasks, as threads and as processes."""

from __future__ import annotations

import asyncio
import multiprocessing
import threading
from dataclasses import dataclass
from typing import TYPE_CHECKING

import cloudpickle
import pytest
from space_model import hang, run_terms

import nu
import nustd.kv as kv
from nuspace import (
    ROOT,
    Cell,
    Exists,
    Missing,
    NuspaceError,
    Refused,
    add,
    attach,
    detach,
    edit,
    init_space,
    make,
    set_attribute,
    set_content,
)


if TYPE_CHECKING:
    from collections.abc import Callable


pytestmark = pytest.mark.timeout(120)

#: How often each race is run. Every round has a parent of its own.
ROUNDS = 6

SPAWN = multiprocessing.get_context("spawn")


# --- the ways to run terms at once: each gets rounds of terms and returns what each one raised ---


async def as_tasks(space, path, rounds):
    async def outcome(term):
        try:
            await nu.arun(term, space.ctx)
        except Exception as error:
            return error

    return [await asyncio.gather(*map(outcome, terms)) for terms in rounds]


async def as_threads(space, path, rounds):
    raised = [[None] * len(terms) for terms in rounds]
    together = threading.Barrier(len(rounds[0]), timeout=30)

    def work(n):
        for round, terms in enumerate(rounds):
            together.wait()
            try:
                nu.run(terms[n], space.ctx)
            except Exception as error:
                raised[round][n] = error

    threads = [threading.Thread(target=work, args=(n,)) for n in range(len(rounds[0]))]
    for thread in threads:
        thread.start()
    for thread in threads:
        await asyncio.to_thread(thread.join)
    return raised


async def as_processes(space, path, rounds):
    together = SPAWN.Barrier(len(rounds[0]))
    lines = [(terms, SPAWN.Queue()) for terms in zip(*rounds, strict=True)]
    processes = [
        SPAWN.Process(
            target=run_terms, args=(path, cloudpickle.dumps(terms), together, results), daemon=True
        )
        for terms, results in lines
    ]
    for process in processes:
        process.start()
    raised = [await asyncio.to_thread(results.get, timeout=90) for _, results in lines]
    for process in processes:
        process.join(30)
    return list(zip(*raised, strict=True))


WAYS = {"tasks": as_tasks, "threads": as_threads, "processes": as_processes}


# --- the races ---


@dataclass
class Race:
    """What runs at once under a parent ``p`` with the cells ``a``, ``b``, ``c`` and a loose ``x``."""

    #: The terms, given a function from a name to its cell.
    terms: Callable
    #: How many go through.
    winners: int
    #: What the others raise.
    error: type[Exception] | None = None
    #: The names under ``p`` afterwards, as one of these trees.
    trees: tuple[dict, ...] = ()


def count_up(cell):
    counted = nu.int(cell.attributes.get_item("n", 0)) + 1
    return set_attribute(cell, "n", counted)


RACES = {
    "adding one name": Race(
        lambda cell: [add(cell("p"), "new") for _ in range(4)],
        winners=1,
        error=Exists,
        trees=({"a": {}, "b": {}, "c": {}, "new": {}},),
    ),
    "taking one name in different ways": Race(
        lambda cell: [
            add(cell("p"), "x"),
            attach(cell("x"), cell("p"), first=True),
            edit(cell("a"), name="x"),
            edit(cell("b"), name="x"),
        ],
        winners=1,
        error=Exists,
        trees=(
            {"a": {}, "b": {}, "c": {}, "x": {}},
            {"x": {}, "a": {}, "b": {}, "c": {}},
            {"x": {}, "b": {}, "c": {}},
            {"a": {}, "x": {}, "c": {}},
        ),
    ),
    "two moves that make a cycle": Race(
        lambda cell: [attach(cell("a"), cell("b")), attach(cell("b"), cell("a"))],
        winners=1,
        error=Refused,
        trees=({"b": {"a": {}}, "c": {}}, {"a": {"b": {}}, "c": {}}),
    ),
    "three moves that make a cycle": Race(
        lambda cell: [
            attach(cell("a"), cell("b")),
            attach(cell("b"), cell("c")),
            attach(cell("c"), cell("a")),
        ],
        winners=2,
        error=Refused,
        trees=({"c": {"b": {"a": {}}}}, {"a": {"c": {"b": {}}}}, {"b": {"a": {"c": {}}}}),
    ),
    "detach against attach": Race(
        lambda cell: [
            detach(cell("a")),
            attach(cell("a"), cell("b")),
            detach(cell("a")),
            attach(cell("a"), cell("c")),
        ],
        winners=4,
        trees=(
            {"b": {}, "c": {}},
            {"b": {"a": {}}, "c": {}},
            {"b": {}, "c": {"a": {}}},
        ),
    ),
    "a cell under one that is taken out": Race(
        lambda cell: [detach(cell("a")), add(cell("a"), "new"), attach(cell("b"), cell("a"))],
        winners=3,
        trees=({"c": {}},),
    ),
    "one cell given different specs": Race(
        lambda cell: [
            set_content(cell("a"), "x.one", "1"),
            set_content(cell("a"), "x.two", "1"),
            set_content(cell("a"), "x.one", "2", "{}"),
            set_content(cell("a"), "x", "1"),
        ],
        winners=3,
        error=Refused,
        trees=({"a": {}, "b": {}, "c": {}},),
    ),
}


async def rounds_of_cells(space):
    """The ids of each round, by name."""
    rounds = []
    for number in range(ROUNDS):
        parent = await space.made(add, ROOT, f"p{number}")
        ids = {name: await space.made(add, parent, name) for name in "abc"}
        loose = await space.made(make)
        await space.run(edit(loose, name="x"))
        rounds.append({"p": parent, "x": loose, **ids})
    return rounds


@pytest.fixture
def store(open_store, tmp_path):
    with open_store("sqlite", "shared") as space:
        yield space, str(tmp_path / "shared")


@pytest.mark.parametrize("way", WAYS)
@pytest.mark.parametrize("race", RACES)
async def test_a_race_has_its_winners_and_the_rest_are_refused(store, race, way):
    (space, path), race = store, RACES[race]
    await space.run(init_space())
    rounds = await rounds_of_cells(space)
    terms = [race.terms(lambda name, ids=ids: Cell.from_id(ids[name])) for ids in rounds]
    for raised in await WAYS[way](space, path, terms):
        lost = [type(error) for error in raised if error]
        assert lost == [race.error] * (len(raised) - race.winners), raised
    tree = await space.tree()
    for number in range(ROUNDS):
        assert tree[f"p{number}"] in race.trees


@pytest.mark.parametrize("way", WAYS)
async def test_writers_of_one_cell_do_not_undo_each_other(store, way):
    """Each sets an attribute of its own, and all count one up, from what is there then."""
    space, path = store
    await space.run(init_space() >> add(ROOT, "a"))
    a = Cell.from_path("/a")
    rounds = [
        [set_attribute(a, f"w{n}-{number}", n) >> count_up(a) for n in range(4)]
        for number in range(ROUNDS)
    ]
    raised = await WAYS[way](space, path, rounds)
    assert not any(error for errors in raised for error in errors)
    own = {f"w{n}-{number}": n for n in range(4) for number in range(ROUNDS)}
    assert await space.run(a.attributes) == own | {"n": 4 * ROUNDS}
    await space.stored()


@pytest.mark.parametrize("way", WAYS)
async def test_a_new_space_opened_by_many_at_once_gets_one_root(store, way):
    space, path = store
    ((*raised,),) = await WAYS[way](space, path, [[init_space()] * 4])
    assert raised == [None] * 4
    assert set((await space.stored())["nodes"]) == {ROOT}


async def test_a_mix_of_changes_from_everywhere_keeps_the_store_whole(store):
    """Threads and processes on ten cells, while another reads: it never sees half a change."""
    space, path = store
    await space.run(init_space())
    ids = [await space.made(add, ROOT, f"n{n}") for n in range(10)]

    def line(n):
        for number in range(15):
            cell, other = ids[(n + number) % 10], ids[(3 * n + 7 * number) % 10]
            yield (
                attach(cell, other, first=True),
                attach(cell, ROOT),
                detach(cell),
                edit(cell, name=f"n{number % 4}"),
                kv.atomic(attach(cell, ROOT) >> add(cell, "x") >> detach(other)),
            )[(n + number) % 5]

    rounds = [list(zip(*map(line, range(at, at + 3)), strict=True)) for at in (0, 3)]
    writers = asyncio.gather(
        as_threads(space, path, rounds[0]), as_processes(space, path, rounds[1])
    )
    while not writers.done():
        await space.stored()
        await asyncio.sleep(0.01)
    by_threads, by_processes = await writers
    raised = [error for errors in [*by_threads, *by_processes] for error in errors if error]
    assert all(isinstance(error, NuspaceError) for error in raised), raised
    assert not any(isinstance(error, Missing) for error in raised)
    await space.stored()


# --- cut off in the middle ---


HALF = add(ROOT, "half") >> attach(Cell.from_path("/a"), Cell.from_path("/b"))


async def test_a_process_killed_in_the_middle_leaves_nothing_of_the_change(store, tmp_path):
    space, path = store
    await space.run(init_space() >> add(ROOT, "a") >> add(ROOT, "b"))
    before, flag = await space.stored(), tmp_path / "in-the-middle"
    stuck = kv.atomic(HALF >> nu.IfDo(hang(str(flag)), nu.Noop()) >> detach(Cell.from_path("/b")))
    args = path, cloudpickle.dumps([stuck]), SPAWN.Barrier(1), SPAWN.Queue()
    process = SPAWN.Process(target=run_terms, args=args, daemon=True)
    process.start()
    while not flag.exists():
        assert process.is_alive()
        await asyncio.sleep(0.02)
    process.kill()
    process.join(30)
    assert await space.stored() == before
    await space.run(add(ROOT, "after"))
    assert list(await space.tree()) == ["a", "b", "after"]


async def test_a_task_cancelled_in_the_middle_leaves_nothing_of_the_change(store):
    space, _ = store
    await space.run(init_space() >> add(ROOT, "a") >> add(ROOT, "b"))
    before, reached = await space.stored(), asyncio.Event()

    @nu.host
    def Reached():  # noqa: N802
        reached.set()
        return True

    stuck = kv.atomic(HALF >> nu.IfDo(Reached(), nu.Noop()) >> nu.Delay(600))
    task = asyncio.create_task(space.run(stuck))
    await reached.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert await space.stored() == before
    await space.run(add(ROOT, "after"))
    assert list(await space.tree()) == ["a", "b", "after"]
