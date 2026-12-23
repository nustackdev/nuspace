"""``nuspace.run`` and ``nuspace.execs``: the records, their lifecycle slots, the live indexes, the raises.

No kernel here: the ops only write what is asked and what was observed.
The dispatcher that acts on them has its own tests (test_kernel).

Ported from the plane run, cell run and worker op tests: a plane run is a
run, a cell run is an exec, workers are gone (carriers belong to pools).
"""

from __future__ import annotations

import pytest
from _support import fixed
from _support.made import MADE

import nu
import nuspace
from nuspace.errors import Ended, Missing, Refused, Removed
from nuspace.kernel import seed_live
from nuspace.shapes import (
    EXIT_FAILED,
    EXIT_INTERRUPTED,
    EXIT_KILLED,
    EXIT_OK,
    EXIT_REVOKED,
    ROOT,
    Space,
)


STORES = ("memory", "sqlite")

PROG = "def out():\n    return nu.Noop()\n"

runs = Space.runs
idx = Space.run_indexes


async def do(store, term):
    return await store.run(nuspace.atomic(term))


async def made(store, term):
    return await store.made(nuspace.atomic(term))


#: The plane most tests run.
P = nuspace.Cell.from_id("p")


async def run_of(store, cell=P, **kw):
    return await made(store, nuspace.run.add(cell, into=MADE, **kw))


@pytest.fixture
async def plane(store):
    """A plane ``p`` with cells ``c1``, ``c2``, and a plane ``q`` with ``q1``."""
    await do(
        store,
        fixed.plane(ROOT, PROG, id="p", name="p")
        >> fixed.plane(ROOT, PROG, id="q", name="q")
        >> fixed.cell("p", "s", id="c1", name="c1")
        >> fixed.cell("p", "s", id="c2", name="c2")
        >> fixed.cell("q", "s", id="q1", name="q1"),
    )
    return store


# --- runs -------------------------------------------------------------------------


async def test_add_writes_the_record_its_exec_sheet_history_and_live_entries(plane):
    store = plane
    r = await run_of(store, by="nav", env={"web": {"sid": "s1"}})
    assert r.startswith("r_")
    row = await store.read(runs[r].extract())
    assert {k: row[k] for k in ("cell", "version", "by", "env")} == {
        "cell": [ROOT, "p"],
        "version": 1,
        "by": "nav",
        "env": {"web": {"sid": "s1"}},
    }
    assert "created_at" in row
    assert all(k not in row for k in ("started_at", "ended_at", "exit", "carrier"))
    assert await store.read(idx.history["p"].ids.last()) == r
    assert await store.read(nu.list(idx.live.keys())) == [r]
    assert await store.read(nu.list(idx.live_by_node["p"].ids.keys())) == [r]
    # Its exec sheet is there, empty, so an empty check is one seek.
    assert await store.read(nu.Not(Space.execs[r].live)) is True
    assert await store.read(nuspace.run.any_live("p")) is True


async def test_add_takes_a_cell_by_path_or_id_and_carries_its_chain(plane):
    store = plane
    by_path = await run_of(store, cell=nuspace.Cell.from_path("/p/c1"))
    by_id = await run_of(store, cell=nuspace.Cell.from_id("c1"))
    for r in (by_path, by_id):
        assert await store.read(runs[r].cell) == [ROOT, "p", "c1"]
    assert await store.read(nu.list(idx.live_by_node["c1"].ids.keys())) == [by_path, by_id]


async def test_add_raises_on_a_cell_that_cannot_run(plane):
    store = plane
    with pytest.raises(Missing):
        await do(store, nuspace.run.add(nuspace.Cell.from_id("nope")))
    with pytest.raises(Refused, match="root does not run"):
        await do(store, nuspace.run.add(nuspace.Cell.from_id(ROOT)))
    await do(store, fixed.plane(ROOT, PROG, id="gone", name="gone"))
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("gone")))
    with pytest.raises(Removed):
        await do(store, nuspace.run.add(nuspace.Cell.from_id("gone")))


async def test_start_writes_started_at_once_and_the_carrier(plane):
    store = plane
    r = await run_of(store)
    await do(store, nuspace.run.start(r, carrier={"kind": "mp", "pid": 1}))
    first = await store.read(runs[r].started_at)
    await do(store, nuspace.run.start(r))
    assert await store.read(runs[r].started_at) == first
    with pytest.raises(Missing):
        await do(store, nuspace.run.start("nope"))


async def test_interrupt_kill_and_stop_write_their_times(plane):
    store = plane
    r = await run_of(store)
    await do(store, nuspace.run.start(r))
    await do(store, nuspace.run.interrupt(r))
    asked = await store.read(runs[r].interrupt_at)
    await do(store, nuspace.run.stop(r, grace=30.0))
    row = await store.read(runs[r].extract())
    assert row["interrupt_at"] >= asked
    assert row["kill_at"] == pytest.approx(row["interrupt_at"] + 30.0)
    # An earlier kill_at wins.
    await do(store, nuspace.run.kill(r))
    killed = await store.read(runs[r].kill_at)
    assert killed < row["kill_at"]
    await do(store, nuspace.run.stop(r, grace=60.0))
    assert await store.read(runs[r].kill_at) == killed
    for op in (nuspace.run.interrupt, nuspace.run.kill, nuspace.run.stop):
        with pytest.raises(Missing):
            await do(store, op("nope"))


async def test_stop_and_kill_revoke_a_pending_run(plane):
    store = plane
    for op in (nuspace.run.stop, nuspace.run.kill):
        r = await run_of(store)
        await do(store, op(r))
        row = await store.read(runs[r].extract())
        assert row["exit"] == EXIT_REVOKED
        assert "ended_at" in row
        assert "kill_at" not in row
        assert await store.read(idx.live.contains(r)) is False
    # An interrupt on a pending run is cooperative: it waits for the run to start.
    r = await run_of(store)
    await do(store, nuspace.run.interrupt(r))
    assert await store.read(runs[r].ended_at.exists()) is False


async def test_asks_on_an_ended_run_are_no_ops(plane):
    store = plane
    r = await run_of(store)
    await do(store, nuspace.run.end(r, EXIT_OK))
    await do(store, nuspace.run.interrupt(r) >> nuspace.run.kill(r) >> nuspace.run.stop(r))
    row = await store.read(runs[r].extract())
    assert all(k not in row for k in ("interrupt_at", "kill_at"))
    assert row["exit"] == EXIT_OK


async def test_end_takes_it_out_of_live_once(plane):
    store = plane
    r = await run_of(store)
    await do(store, nuspace.run.end(r, EXIT_KILLED, "torn down"))
    row = await store.read(runs[r].extract())
    assert (row["exit"], row["error"]) == (EXIT_KILLED, "torn down")
    assert "ended_at" in row
    assert await store.read(idx.live.extract()) == {}
    assert await store.read(idx.live_by_node["p"].ids.extract()) == {}
    assert await store.read(nuspace.run.any_live("p")) is False
    with pytest.raises(Ended):
        await do(store, nuspace.run.end(r, EXIT_OK))
    with pytest.raises(Ended):
        await do(store, nuspace.run.start(r))


async def test_end_ok_or_interrupted_is_written_failed_when_an_execs_latest_attempt_failed(plane):
    store = plane
    for asked in (EXIT_OK, EXIT_INTERRUPTED):
        r = await run_of(store)
        await do(store, nuspace.run.start(r))
        x = await made(
            store, nuspace.execs.begin(r, "c1", [ROOT, "p", "c1"], version=1, ran="", into=MADE)
        )
        await do(store, nuspace.execs.end(r, "c1", x, EXIT_FAILED, "boom"))
        await do(store, nuspace.run.end(r, asked))
        assert await store.read(runs[r].exit) == EXIT_FAILED
    # Killed stays killed.
    r = await run_of(store)
    x = await made(
        store, nuspace.execs.begin(r, "c1", [ROOT, "p", "c1"], version=1, ran="", into=MADE)
    )
    await do(store, nuspace.execs.end(r, "c1", x, EXIT_FAILED, "boom"))
    await do(store, nuspace.run.end(r, EXIT_KILLED))
    assert await store.read(runs[r].exit) == EXIT_KILLED


async def test_live_by_holds_the_live_runs_one_asker_added(plane):
    store = plane
    mine = await run_of(store, by="nav")
    other = await run_of(store, by="init")
    late = await run_of(store, nuspace.Cell.from_id("q"), by="nav")
    assert await store.read(nuspace.run.live_by("nav")) == [mine, late]
    await do(store, nuspace.run.end(mine, EXIT_KILLED))
    assert await store.read(nuspace.run.live_by("nav")) == [late]
    assert await store.read(nuspace.run.live_by("init")) == [other]
    await run_of(store)
    assert await store.read(idx.live_by.contains("")) is False


async def test_seed_live_fills_live_by_once_for_a_space_made_before_it(plane):
    store = plane
    r = await run_of(store, by="nav")
    await do(store, idx.live_by.erase())
    await do(store, seed_live())
    assert await store.read(nuspace.run.live_by("nav")) == [r]


async def test_end_refuses_an_unknown_exit(plane):
    store = plane
    r = await run_of(store)
    with pytest.raises(Refused, match="exit"):
        await do(store, nuspace.run.end(r, "fine"))
    with pytest.raises(Refused, match="exit"):
        await do(store, nuspace.run.end(r, nu.Str("fine")))
    with pytest.raises(Missing):
        await do(store, nuspace.run.end("nope", EXIT_OK))


async def test_any_live_raises_on_a_missing_node_and_reads_false_on_one_never_run(plane):
    store = plane
    assert await store.read(nuspace.run.any_live("p")) is False
    with pytest.raises(Missing):
        await store.read(nuspace.run.any_live("nope"))


async def test_wait_returns_once_the_run_ended(plane):
    store = plane
    r = await run_of(store)
    ender = nu.Delay(0.05) >> nuspace.atomic(nuspace.run.end(r, EXIT_OK))
    await store.run(nu.Timeout(5, nuspace.bracketed(nuspace.run.wait(r)) | ender))
    # Already ended: at once.
    await store.run(nu.Timeout(5, nuspace.bracketed(nuspace.run.wait(r))))
    with pytest.raises(Missing):
        await store.run(nuspace.bracketed(nuspace.run.wait("nope")))


async def test_on_live_change_fires_on_add(plane):
    store = plane
    writer = (
        nu.Delay(0.05) >> nuspace.atomic(nuspace.run.add(nuspace.Cell.from_id("p"))) >> nu.Park()
    )
    for watch in (nuspace.run.on_live_change(), nuspace.run.on_live_change(cell="p")):
        await store.run(nu.Timeout(5, nu.Race(nu.ReactOnce(nuspace.atomic(watch)), writer)))


# --- execs ------------------------------------------------------------------------


CHAIN = [ROOT, "p", "c1"]


async def begin(store, r, key="c1", chain=CHAIN, version=1, ran=""):
    return await made(
        store, nuspace.execs.begin(r, key, chain, version=version, ran=ran, into=MADE)
    )


@pytest.fixture
async def running(plane):
    store = plane
    r = await run_of(store)
    await do(store, nuspace.run.start(r))
    return store, r


async def test_begin_writes_the_attempt_and_its_live_entry(running):
    store, r = running
    x = await begin(store, r, version=2, ran="t1")
    assert x.startswith("x_")
    row = await store.read(Space.execs[r].cells["c1"].extract())
    assert {k: row[k] for k in ("cell", "node", "version", "attempt", "ran", "out")} == {
        "cell": CHAIN,
        "node": "c1",
        "version": 2,
        "attempt": x,
        "ran": "t1",
        "out": [],
    }
    assert "started_at" in row
    assert await store.read(Space.execs[r].live.extract()) == {"c1": True}
    # A nested key: the chain below the run's cell.
    await begin(store, r, key="q/q1", chain=[ROOT, "p", "q", "q1"])
    assert await store.read(nu.list(Space.execs[r].live.keys())) == ["c1", "q/q1"]


async def test_begin_writes_nothing_in_a_run_that_ended(running):
    store, r = running
    await do(store, nuspace.run.end(r, EXIT_OK))
    assert await begin(store, r) == ""
    assert await store.read(Space.execs[r].cells.extract()) == {}


async def test_end_ends_only_its_own_attempt(running):
    store, r = running
    old = await begin(store, r)
    new = await begin(store, r)
    # A replaced attempt's late end writes nothing.
    await do(store, nuspace.execs.end(r, "c1", old, EXIT_INTERRUPTED))
    row = await store.read(Space.execs[r].cells["c1"].extract())
    assert "ended_at" not in row
    await do(store, nuspace.execs.end(r, "c1", new, EXIT_OK))
    row = await store.read(Space.execs[r].cells["c1"].extract())
    assert row["exit"] == EXIT_OK
    assert await store.read(Space.execs[r].live.extract()) == {}
    # Ending again writes nothing.
    await do(store, nuspace.execs.end(r, "c1", new, EXIT_FAILED, "late"))
    assert await store.read(Space.execs[r].cells["c1"].exit) == EXIT_OK


async def test_a_failed_end_counts_until_a_new_attempt_replaces_it(running):
    store, r = running
    failed = Space.execs[r].failed
    x = await begin(store, r)
    await do(store, nuspace.execs.end(r, "c1", x, EXIT_FAILED, "boom"))
    assert await store.read(failed.extract()) == {"c1": True}
    # A new attempt replaces the failed one.
    await begin(store, r)
    assert await store.read(failed.extract()) == {}


async def test_settle_ends_a_live_attempt_or_records_one_that_never_began(running):
    store, r = running
    x = await begin(store, r, version=1, ran="")
    await do(
        store,
        nuspace.execs.settle(r, "c1", CHAIN, version=1, ran="", exit=EXIT_FAILED, error="gone"),
    )
    row = await store.read(Space.execs[r].cells["c1"].extract())
    assert (row["attempt"], row["exit"], row["error"]) == (x, EXIT_FAILED, "gone")
    # Never began: a record for the key, ended.
    await do(
        store,
        nuspace.execs.settle(r, "c2", [ROOT, "p", "c2"], version=3, ran="t", exit=EXIT_FAILED),
    )
    row = await store.read(Space.execs[r].cells["c2"].extract())
    assert (row["version"], row["ran"], row["exit"]) == (3, "t", EXIT_FAILED)
    assert await store.read(Space.execs[r].live.extract()) == {}
    # Ended at the same key already: kept.
    await do(
        store,
        nuspace.execs.settle(r, "c2", [ROOT, "p", "c2"], version=3, ran="t", exit=EXIT_OK),
    )
    assert await store.read(Space.execs[r].cells["c2"].exit) == EXIT_FAILED


async def test_interrupt_restart_and_stop_write_the_control(running):
    store, r = running
    await begin(store, r)
    await do(store, nuspace.execs.interrupt(r, "c1"))
    row = await store.read(Space.execs[r].cells["c1"].extract())
    assert row["interrupt_at"] >= row["started_at"]
    await do(store, nuspace.execs.stop(r, "c1"))
    stopped = await store.read(Space.execs[r].cells["c1"].stopped_at)
    await do(store, nuspace.execs.stop(r, "c1"))
    assert await store.read(Space.execs[r].cells["c1"].stopped_at) == stopped
    await do(store, nuspace.execs.restart(r, "c1"))
    row = await store.read(Space.execs[r].cells["c1"].extract())
    assert row["token"].startswith("t_")
    assert "stopped_at" not in row
    token = row["token"]
    await do(store, nuspace.execs.restart(r, "c1"))
    assert await store.read(Space.execs[r].cells["c1"].token) != token
    assert await store.read(Space.execs[r].asked_at.exists()) is True
    with pytest.raises(Missing):
        await do(store, nuspace.execs.interrupt(r, "nope"))


async def test_exec_end_refuses_an_unknown_exit(running):
    store, r = running
    await begin(store, r)
    with pytest.raises(Refused, match="exit"):
        await do(store, nuspace.execs.end(r, "c1", "x", "maybe"))
