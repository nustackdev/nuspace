"""What is written down of a run: by ``run``, by ``add`` and ``end``, and how it is read."""

from __future__ import annotations

import asyncio
import time
from contextlib import contextmanager

import pytest
from cell_model import Held
from run_model import content
from run_specs import log

import nu
import nustd.kv as kv
from nuspace.cell import Cell, detach, set_content
from nuspace.cell import add as cell_add
from nuspace.errors import Missing, Refused, Unbuildable
from nuspace.run import Here, Run, add, end, run, runs_of
from nuspace.store import ROOT, Space, init_space


pytestmark = pytest.mark.timeout(30)

BOTH = pytest.mark.parametrize("cells", ["memory", "sqlite"], indirect=True)


@pytest.fixture
def written(runs):
    """Reads all records, oldest first, once the children and the indexes are found to agree."""

    async def written():
        every = nu.Dict.of(runs=Space.runs, children=Space.run_children, indexes=Space.run_indexes)
        stored = await runs.cells.run(kv.atomic(every))
        records, parents = stored["runs"], stored["indexes"]["parents"]
        children = {id: list(row["ids"]) for id, row in stored["children"].items()}
        by_cell = {id: set(row["ids"]) for id, row in stored["indexes"]["by_cell"].items()}
        assert children.keys() == records.keys()
        assert parents == {kid: id for id, kids in children.items() for kid in kids}
        assert {id: cell for cell, ids in by_cell.items() for id in ids} == {
            id: record["cell"] for id, record in records.items()
        }
        return sorted(
            ({"id": id, "parent": parents.get(id), **record} for id, record in records.items()),
            key=lambda record: record["started_at"],
        )

    return written


@contextmanager
def busy(runs, term):
    """``term`` is written by somebody who keeps the store for a while."""
    holding = asyncio.create_task(runs.cells.run(kv.atomic(term >> nu.Delay(0.3))))
    try:
        yield holding
    finally:
        holding.cancel()


# --- what run writes ---


@BOTH
@pytest.mark.parametrize("sync", [False, True], ids=["async", "sync"])
async def test_a_run_that_ends_well(runs, written, sync):
    args, before = "args = {'text': 'a'}", time.time()
    cell = runs.cell("a", "say", args)
    if sync:
        await asyncio.to_thread(runs.cells.run_sync, run(cell))
    else:
        await runs.run(cell)
    (record,) = await written()
    assert before <= record.pop("started_at") <= record.pop("ended_at") <= time.time()
    del record["id"]
    assert record == {"parent": None, "cell": cell, **content("say", args), "exit": "ok"}


@BOTH
@pytest.mark.parametrize("sync", [False, True], ids=["async", "sync"])
@pytest.mark.parametrize(
    ("spec", "error", "text"),
    [
        ("given", ZeroDivisionError, "ZeroDivisionError: division by zero"),
        ("nope", Unbuildable, "nuspace.errors.Unbuildable: cell /a "),
        (None, Unbuildable, "has no content"),
    ],
    ids=["raises", "does not build", "no content"],
)
async def test_a_run_that_fails(runs, written, sync, spec, error, text):
    failing = runs.does("a", log(nu.Div(1, 0)))
    if spec is None:
        await runs.cells.run(kv.atomic(Space.content.del_item(failing)))
    elif spec != "given":
        await runs.cells.run(set_content(failing, **content(spec)))
    with pytest.raises(error):
        if sync:
            await asyncio.to_thread(runs.cells.run_sync, run(failing))
        else:
            await runs.run(failing)
    (record,) = await written()
    assert record["exit"] == "failed"
    assert text in record["error"]
    assert "ended_at" in record
    assert ("spec" in record) == (spec is not None)


async def test_no_cell_no_run(runs, written):
    with pytest.raises(Missing):
        await runs.run("nope")
    assert await written() == []


class MuteError(Exception):
    def __str__(self):
        raise ValueError("no words")


def broken_syntax_error():
    """One that ``traceback`` fails on."""
    error = SyntaxError("x")
    error.lineno, error.text = 1, 5
    return error


@pytest.mark.parametrize("error", [MuteError(), broken_syntax_error(), ValueError("\udc80 \0")])
async def test_an_error_with_odd_words_is_the_one_raised(runs, written, error):
    def fail():
        raise error

    cell = runs.does("a", log(nu.host(fail)()))
    # Not left to pytest, which can't put all of them into words either.
    (raised,) = await asyncio.gather(runs.run(cell), return_exceptions=True)
    assert raised is error
    (record,) = await written()
    assert record["exit"] == "failed"
    assert type(error).__name__ in record["error"]


async def test_a_long_error_is_cut(runs, written):
    with pytest.raises(RuntimeError, match=r"x{5000}"):
        await runs.run(runs.does("a", nu.Raise("x" * 5000)))
    assert len((await written())[0]["error"]) == 1000


@BOTH
async def test_a_cancelled_task_and_the_loser_of_a_race_are_cancelled(runs, written):
    parked = runs.does("a", log("in") >> nu.Park())
    with runs.meanwhile(run(parked)) as task:
        await runs.until(lambda: runs.said == ["in"])
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    await runs.cells.run(nu.Race(run(parked), nu.Delay(0.05)))
    await runs.cells.run(nu.Timeout(0.05, run(parked), on_timeout=nu.Noop()))
    records = await written()
    assert [record["exit"] for record in records] == ["cancelled"] * 3
    assert all("ended_at" in record and "error" not in record for record in records)


async def test_many_cancelled_at_once_all_end_while_others_write(runs, written):
    """Also those that are cancelled while they wait for their turn to write."""
    cells = nu.ForEachParAsync([runs.does("a", nu.Delay(0.05))] * 60, run)
    for wait in (0.05, 0.06, 0.07, 0.08, 0.1):
        await runs.cells.run(nu.Race(cells, nu.Delay(wait)))
    exits = [record.get("exit") for record in await written()]
    assert set(exits) <= {"ok", "cancelled"}


@BOTH
async def test_all_that_is_below_a_cancelled_run_ends_too(runs, written):
    leaf = runs.does("leaf", log("in") >> nu.Park())
    middle = runs.does("middle", nu.ParallelAsync(*[run(leaf)] * 8))
    top = runs.does("top", nu.ParallelAsync(*[run(middle)] * 3))
    with runs.meanwhile(run(top)) as task:
        await runs.until(lambda: runs.said == ["in"] * 24)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert [record["exit"] for record in await written()] == ["cancelled"] * 28


@pytest.mark.parametrize("cells", ["sqlite"], indirect=True)
@pytest.mark.parametrize("ends", ["ok", "cancelled"])
async def test_a_cancel_while_the_end_waits_for_the_writer(runs, written, ends):
    """Another writer holds the store when the program ends, and the cancel comes then."""
    program = nu.Noop() if ends == "ok" else nu.Park()
    cell = runs.does("a", log("in") >> nu.Delay(0.05) >> program)
    with runs.meanwhile(run(cell)) as task:
        await runs.until(lambda: runs.said == ["in"])
        with busy(runs, Space.info.created_at.set(1.0)) as holding:
            await asyncio.sleep(0.15)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
            await holding
    assert [record["exit"] for record in await written()] == [ends]


@pytest.mark.parametrize("cells", ["sqlite"], indirect=True)
async def test_a_cancel_before_it_begins_writes_nothing(runs, written):
    cell = runs.cell("a", "say")
    with busy(runs, Space.info.created_at.set(1.0)) as holding:
        await asyncio.sleep(0.05)
        with runs.meanwhile(run(cell)) as task:
            await asyncio.sleep(0.05)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        await holding
    assert (runs.said, await written()) == ([], [])


@pytest.mark.parametrize("cells", ["sqlite"], indirect=True)
async def test_somebody_ends_it_while_its_end_waits_for_the_writer(runs, written):
    """Its own end comes too late then, and the caller gets the value all the same."""
    cell = runs.does("a", nu.let(lambda _: nu.Int(5), _=log("in") >> nu.Delay(0.15)))
    with runs.meanwhile(run(cell, into=Held.id)) as task:
        await runs.until(lambda: runs.said == ["in"])
        with busy(runs, end(Held.id, "failed", error="given up")) as holding:
            assert await task == 5
            await holding
    (record,) = await written()
    assert (record["exit"], record["error"]) == ("failed", "given up")


async def test_the_error_of_the_program_is_told_when_its_end_can_not_be_written(runs):
    gone = kv.atomic(Space.runs.clear())
    with pytest.raises(ZeroDivisionError):
        await runs.run(runs.does("a", gone >> log(nu.Div(1, 0))))
    with pytest.raises(Missing, match="no run"):
        await runs.run(runs.does("b", gone))


async def test_an_end_that_is_written_already_is_left(runs, written):
    value = await runs.cells.run(run(runs.does("a", end(Here.run, "failed", error="given up"))))
    (record,) = await written()
    assert (value, record["exit"], record["error"]) == (None, "failed", "given up")


async def test_the_content_is_the_one_at_the_start(runs, written):
    change = set_content(Cell(Here.cell), **content("say"))
    cell = runs.does("a", change)
    await runs.run(cell)
    await runs.run(cell)
    assert [record["spec"] for record in await written()] == ["running.given", "running.say"]


# --- the forest ---


async def test_a_run_is_the_child_of_the_one_that_started_it(runs, written):
    inner = runs.does("inner", log(Here.run))
    failing = runs.does("failing", nu.Raise("x"))
    middle = runs.does("middle", run(inner) >> nu.TryCatch(run(failing), catch=run(inner)))
    await runs.run(runs.does("outer", run(middle)))
    await runs.run(inner)
    outer, mid, one, failed, two, alone = await written()
    assert [record["parent"] for record in (outer, mid, alone)] == [None, outer["id"], None]
    assert {record["parent"] for record in (one, failed, two)} == {mid["id"]}
    assert runs.said == [one["id"], two["id"], alone["id"]]
    assert [failed["exit"], mid["exit"], outer["exit"]] == ["failed", "ok", "ok"]
    children = await runs.cells.run(Run(mid["id"]).children().to_list())
    assert children == [one["id"], failed["id"], two["id"]]


@pytest.mark.parametrize("sync", [False, True], ids=["async", "sync"])
async def test_a_cell_that_runs_itself_is_a_line_of_runs(runs, written, sync):
    again = nu.IfDo(Held.log.len() < 10, run(Cell(Here.cell)))
    cell = runs.does("a", log(Here.run) >> again)
    if sync:
        await asyncio.to_thread(runs.cells.run_sync, run(cell))
    else:
        await runs.run(cell)
    records = await written()
    assert [record["id"] for record in records] == runs.said
    assert [record["parent"] for record in records] == [None, *runs.said[:-1]]
    assert {(record["cell"], record["exit"]) for record in records} == {(cell, "ok")}


@BOTH
@pytest.mark.parametrize("place", ["loop", "threads", "sync threads"])
async def test_side_by_side_each_run_has_its_own_parent(runs, written, place):
    leaf = runs.does("leaf", log(Here.run))
    outer = [runs.does(f"n{n}", run(leaf) >> run(leaf)) for n in range(8)]
    arms = nu.ParallelAsync if place == "loop" else nu.ParallelThreaded
    if place == "sync threads":
        await asyncio.to_thread(nu.run, arms(*map(run, outer)), runs.cells.ctx, max_parallel=4)
    else:
        await nu.arun(arms(*map(run, outer)), runs.cells.ctx, max_parallel=4)
    records = await written()
    roots = {record["id"] for record in records if record["parent"] is None}
    assert {record["cell"] for record in records if record["id"] in roots} == set(outer)
    below = [record["parent"] for record in records if record["cell"] == leaf]
    assert sorted(below) == sorted([*roots] * 2)
    assert {record["exit"] for record in records} == {"ok"}


async def test_a_run_in_another_space_is_a_root_run_there(runs, written):
    there = nu.With(
        kv.memory_navigator(tags=(Space,)),
        body=init_space()
        >> nu.TryCatch(run(ROOT), catch=nu.Noop())
        >> log(Run(runs_of(ROOT).first()).parent()),
    )
    await runs.run(runs.does("a", there))
    assert runs.said == [None]
    assert len(await written()) == 1


# --- into ---


async def test_into_has_the_id_before_the_program_is_built(runs):
    """Also when it never builds, and others can follow the run by it."""

    class Mine(nu.Shape):
        run = nu.StrRef.slot()

    told = nu.TryCatch(run(ROOT, into=Mine.run), catch=log(Mine.run, Run(Mine.run).exit))
    await runs.cells.run(nu.let(Mine, told, run=""))
    id, exit = runs.said
    assert (exit, await runs.cells.run(runs_of(ROOT).to_list())) == ("failed", [id])


async def test_into_can_be_in_the_store_and_is_set_when_the_run_begins(runs):
    last = Space.nodes[ROOT].attributes["last"]
    await runs.cells.run(run(runs.does("a", log(kv.atomic(last), Here.run)), into=last))
    assert len(set(runs.said)) == 1


async def test_a_run_is_watched_while_it_goes(runs):
    class Mine(nu.Shape):
        run = nu.StrRef.slot()

    mine = Run(Mine.run)
    cell = runs.does("a", log("in") >> nu.Delay(0.05))
    ended = nu.WaitUntil(mine.on_change(), mine.exit.is_null().not_())
    watch = nu.WhileDo(Mine.run == "", nu.Delay(0.002)) >> log(mine.exit) >> ended >> log(mine.exit)
    both = nu.ParallelAsync(run(cell, into=Mine.run), watch)
    await runs.cells.run(nu.let(Mine, both, run=""))
    assert sorted(runs.said, key=str) == [None, "in", "ok"]


# --- the ops ---


async def test_add_and_end_write_a_run_by_hand(runs, written):
    cell, made = runs.cell("a", "say"), runs.cells.made
    outer = made(add, cell)
    inner = made(add, cell, parent=Run(outer))
    empty = made(add, ROOT, parent=nu.Literal(None))
    await runs.cells.run(end(inner, "failed", error="why") >> end(outer, "ok"))
    first, second, third = await written()
    assert (first["id"], first["parent"], first["exit"]) == (outer, None, "ok")
    assert (second["id"], second["parent"], second["error"]) == (inner, outer, "why")
    assert (third["id"], third.keys()) == (empty, {"id", "parent", "cell", "started_at"})


@pytest.mark.parametrize(
    ("op", "error", "reason"),
    [
        (lambda _: add("nope"), Missing, "no cell nope"),
        (lambda _: add(ROOT, parent="nope"), Missing, "no run nope"),
        (lambda _: add(ROOT, parent=Run.from_id("nope")), Missing, "no run nope"),
        (lambda _: end("nope", "ok"), Missing, "no run nope"),
        (lambda id: end(id, "fine"), Refused, "ok, failed, cancelled, not 'fine'"),
        (lambda id: end(id, "ok", error="x"), Refused, "ends ok has no error"),
        (lambda id: end(id, "failed", error=5), Refused, "of type int, not a text"),
        (lambda id: end(id, "ok") >> end(id, "ok"), Refused, "has ended"),
    ],
)
async def test_the_ops_refuse(runs, written, op, error, reason):
    id = runs.cells.made(add, ROOT)
    before = await written()
    with pytest.raises(error, match=reason):
        await runs.cells.run(kv.atomic(op(id)))
    assert await written() == before


# --- reading ---


async def test_a_run_reads_what_is_stored(runs):
    cell = runs.cell("a", "say", "args = {}")
    id = runs.cells.made(add, cell)
    child = runs.cells.made(add, ROOT, parent=id)
    await runs.cells.run(end(id, "failed", error="why") >> detach(cell))
    it = Run.from_id(id)
    fields = nu.List.of(
        it.id, it.cell, it.cell.name, it.spec, it.version, it.args, it.exit, it.error
    )
    assert await runs.cells.run(fields) == [
        *(id, cell, "a", "running.say", "0.1.0", "args = {}", "failed", "why")
    ]
    assert await runs.cells.run(it.started_at <= it.ended_at)
    around = nu.List.of(it.children().to_list(), Run(child).parent(), it.exists())
    assert await runs.cells.run(around) == [[child], id, True]


async def test_where_there_is_no_run_nothing_is_read(runs):
    it = Run.from_id("nope")
    for gone in (it, it.parent()):
        values = (gone.id, gone.cell, gone.spec, gone.started_at, gone.exit, gone.parent())
        assert await runs.cells.run(nu.List.of(*(v.fallback(None) for v in values))) == [None] * 6
        assert await runs.cells.run(gone.children().to_list()) == []
        assert not await runs.cells.run(gone.exists())
        with pytest.raises(Missing, match="no run"):
            await runs.cells.run(gone.on_change())
    for cell in (ROOT, Cell.from_id("nope")):
        assert await runs.cells.run(runs_of(cell).to_list()) == []


async def test_the_runs_of_a_cell_are_in_order(runs):
    b = runs.cell("b", "say")
    ids = [runs.cells.made(add, cell) for cell in (b, ROOT, b, b)]
    assert await runs.cells.run(runs_of(b).to_list()) == [ids[0], *ids[2:]]


async def test_a_watch_hears_the_end_of_its_run_only(runs):
    one, other = (runs.cells.made(add, ROOT) for _ in range(2))
    heard = []
    await runs.cells.listen(Run(one).on_change(), heard.append)
    await runs.cells.run(end(other, "ok") >> add(ROOT, parent=one))
    runs.cells.settle()
    assert heard == []
    await runs.cells.run(end(one, "ok"))
    runs.cells.settle()
    assert set(heard) == {one}


# --- stores ---


@pytest.mark.parametrize("sync", [False, True], ids=["async", "sync"])
@pytest.mark.parametrize("kind", ["memory", "sqlite", "lmdb"])
async def test_runs_are_written_on_any_store(open_store, kind, sync):
    with open_store(kind, sync=sync) as space:
        await space.run(init_space() >> cell_add(ROOT, "a", **content("kinds")))
        await space.run(run(Cell.from_path("/a")))
        with pytest.raises(Unbuildable):
            await space.run(run(ROOT))
        for cell, exit in (Cell.from_path("/a"), "ok"), (ROOT, "failed"):
            assert await space.run(Run(runs_of(cell).first()).exit) == exit


async def test_two_that_hold_one_store_run_side_by_side(open_store):
    """As two processes do: neither knows of the other but by the file."""
    a = Cell.from_path("/a")
    with open_store("sqlite", "shared") as one, open_store("sqlite", "shared") as other:
        await one.run(init_space() >> cell_add(ROOT, "a", **content("kinds")))
        ten = nu.ParallelAsync(*[run(a)] * 10)
        await asyncio.gather(one.run(ten), other.run(ten))
        exits = runs_of(a).map(lambda id: Run(id).exit).to_list()
        assert await one.run(exits) == ["ok"] * 20


async def test_an_older_store_gets_them_on_the_next_open(runs, written):
    cell = runs.cell("a", "say")
    parts = (Space.runs, Space.run_children, Space.run_indexes)
    await runs.cells.run(kv.atomic(nu.Sequential(*(part.erase() for part in parts))))
    await runs.cells.run(init_space())
    assert await written() == []
    await runs.run(cell)
    assert [record["exit"] for record in await written()] == ["ok"]
