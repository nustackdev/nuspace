"""``nuspace.run``: tickets and Runs, the attempt, the control, the children index, the live indexes, the raises.

No kernel here: the ops only write what is asked and what was observed.
The dispatcher that acts on them has its own tests (test_kernel).

One set of ops for every level: a top-level Run (``add``) and a child Run
(``ensure_child``) take the same ``begin``, ``end``, ``settle``,
``interrupt``, ``stop`` and ``restart``; only ``kill`` and the live
indexes are top level only.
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
    ATTEMPTS_CAP,
    EXIT_FAILED,
    EXIT_INTERRUPTED,
    EXIT_KILLED,
    EXIT_OK,
    EXIT_REVOKED,
    ROOT,
    STATE_ENDED,
    STATE_PENDING,
    STATE_RUNNING,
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


async def begin(store, r, version=1, ran=""):
    return await made(store, nuspace.run.begin(r, version=version, ran=ran, into=MADE))


async def child(store, r, cell="c1"):
    return await made(store, nuspace.run.ensure_child(r, cell, into=MADE))


async def state(store, r):
    return await store.read(runs[r].state)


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


@pytest.fixture
async def running(plane):
    """A top-level Run of ``p`` with an attempt begun."""
    store = plane
    r = await run_of(store)
    await begin(store, r)
    return store, r


# --- asking -------------------------------------------------------------------------


async def test_add_writes_the_ticket_the_run_its_history_and_live_entries(plane):
    store = plane
    r = await run_of(store, by="nav", env={"web": {"sid": "s1"}})
    assert r.startswith("r_")
    ticket = await store.read(Space.tickets[r].extract())
    assert {k: ticket[k] for k in ("parent", "node", "version")} == {
        "parent": ROOT,
        "node": "p",
        "version": 1,
    }
    row = await store.read(runs[r].extract())
    assert {
        k: row[k]
        for k in ("parent", "node", "parent_run", "root", "by", "env", "manager", "state", "token")
    } == {
        "parent": ROOT,
        "node": "p",
        "parent_run": "",
        "root": r,
        "by": "nav",
        "env": {"web": {"sid": "s1"}},
        "manager": "kernel",
        "state": STATE_PENDING,
        "token": "",
    }
    assert row["created_at"] == ticket["requested_at"]
    assert (row["attempt"], row["attempts"], row["children"]) == ("", [], {})
    assert all(k not in row for k in ("started_at", "ended_at", "exit", "carrier"))
    assert await store.read(idx.history["p"].ids.last()) == r
    assert await store.read(nu.list(idx.live.keys())) == [r]
    assert await store.read(nu.list(idx.live_by_node["p"].ids.keys())) == [r]
    assert await store.read(nuspace.run.any_live("p")) is True


async def test_add_takes_a_cell_by_path_or_id_and_names_its_entry(plane):
    store = plane
    by_path = await run_of(store, cell=nuspace.Cell.from_path("/p/c1"))
    by_id = await run_of(store, cell=nuspace.Cell.from_id("c1"))
    for r in (by_path, by_id):
        assert (await store.read(runs[r].parent), await store.read(runs[r].node)) == ("p", "c1")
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


async def test_ensure_child_makes_one_run_per_cell_and_finds_it_after(running):
    store, r = running
    assert await store.read(nuspace.run.child_of(r, "c1")) == ""
    c = await child(store, r)
    assert c.startswith("r_") and c != r
    row = await store.read(runs[c].extract())
    assert {
        k: row[k] for k in ("parent", "node", "parent_run", "root", "manager", "state", "token")
    } == {
        "parent": "p",
        "node": "c1",
        "parent_run": r,
        "root": r,
        "manager": "prog",
        "state": STATE_PENDING,
        "token": "",
    }
    assert "by" not in row and "env" not in row
    # Found, never made twice; the index entry names it.
    assert await child(store, r) == c
    assert await store.read(nuspace.run.child_of(r, "c1")) == c
    assert await store.read(runs[r].children.extract()) == {"c1": c}
    # A child is in no top-level index.
    assert c not in await store.read(idx.live.extract())
    with pytest.raises(Missing):
        await do(store, nuspace.run.ensure_child("nope", "c1", into=MADE))


async def test_a_grandchild_takes_its_root_from_its_parent(running):
    store, r = running
    c = await child(store, r, "q")
    await begin(store, c)
    g = await child(store, c, "q1")
    row = await store.read(runs[g].extract())
    assert (row["parent"], row["parent_run"], row["root"]) == ("q", c, r)


# --- the attempt ---------------------------------------------------------------------


async def test_start_writes_the_carrier_and_overwrites_it(plane):
    store = plane
    r = await run_of(store)
    await do(store, nuspace.run.start(r, carrier={"kind": "mp", "pid": 1}))
    assert await store.read(runs[r].carrier) == {"kind": "mp", "pid": 1}
    await do(store, nuspace.run.start(r, carrier={"kind": "mp", "pid": 2}))
    assert await store.read(runs[r].carrier) == {"kind": "mp", "pid": 2}
    with pytest.raises(Missing):
        await do(store, nuspace.run.start("nope"))
    await do(store, nuspace.run.stop(r))
    with pytest.raises(Ended):
        await do(store, nuspace.run.start(r))


async def test_start_takes_an_ended_child_its_manager_begins_again(running):
    store, r = running
    c = await child(store, r)
    await do(store, nuspace.run.end(c, await begin(store, c), EXIT_OK))
    assert await state(store, c) == STATE_ENDED
    await do(store, nuspace.run.start(c, carrier={"kind": "mp", "pid": 3}))
    assert await store.read(runs[c].carrier) == {"kind": "mp", "pid": 3}


async def test_begin_writes_the_attempt_and_runs(plane):
    store = plane
    r = await run_of(store)
    a = await begin(store, r, version=2, ran="t1")
    assert a.startswith("a_")
    row = await store.read(runs[r].extract())
    assert {k: row[k] for k in ("attempt", "version", "ran", "state", "out")} == {
        "attempt": a,
        "version": 2,
        "ran": "t1",
        "state": STATE_RUNNING,
        "out": [],
    }
    assert "started_at" in row
    assert all(k not in row for k in ("ended_at", "exit", "interrupt_at"))


async def test_begin_puts_a_child_in_its_parents_live_set_and_out_of_failed(running):
    store, r = running
    c = await child(store, r)
    a = await begin(store, c)
    assert await store.read(runs[r].live_children.extract()) == {"c1": True}
    await do(store, nuspace.run.end(c, a, EXIT_FAILED, "boom"))
    assert await store.read(runs[r].live_children.extract()) == {}
    assert await store.read(runs[r].failed_children.extract()) == {"c1": True}
    # A new attempt replaces the failed one.
    await begin(store, c)
    assert await store.read(runs[r].failed_children.extract()) == {}


async def test_begin_writes_nothing_when_no_attempt_may_begin(running):
    store, r = running
    # A child under a parent that is not running.
    pending = await run_of(store)
    c = await child(store, pending)
    assert await begin(store, c) == ""
    assert await state(store, c) == STATE_PENDING
    # A stopped child.
    s = await child(store, r, "c2")
    await do(store, nuspace.run.stop(s))
    assert await begin(store, s) == ""
    # An ended top-level Run.
    a = await store.read(runs[r].attempt)
    await do(store, nuspace.run.end(r, a, EXIT_OK))
    assert await begin(store, r) == ""
    assert await store.read(runs[r].attempt) == a
    # No row.
    assert await begin(store, "nope") == ""


async def test_end_ends_only_its_own_live_attempt_and_rings_it(running):
    store, r = running
    old = await store.read(runs[r].attempt)
    new = await begin(store, r)
    # A replaced attempt's late end writes nothing.
    await do(store, nuspace.run.end(r, old, EXIT_INTERRUPTED))
    assert await state(store, r) == STATE_RUNNING
    await do(store, nuspace.run.end(r, new, EXIT_KILLED, "torn down"))
    row = await store.read(runs[r].extract())
    assert (row["exit"], row["error"], row["state"]) == (EXIT_KILLED, "torn down", STATE_ENDED)
    assert row["attempts"] == [[new, row["started_at"], row["ended_at"], EXIT_KILLED]]
    assert await store.read(idx.live.extract()) == {}
    assert await store.read(idx.live_by_node["p"].ids.extract()) == {}
    assert await store.read(nuspace.run.any_live("p")) is False
    # Ending again writes nothing.
    await do(store, nuspace.run.end(r, new, EXIT_FAILED, "late"))
    assert await store.read(runs[r].exit) == EXIT_KILLED


async def test_an_ok_end_stays_ok_whatever_a_child_did(running):
    store, r = running
    c = await child(store, r)
    ca = await begin(store, c)
    await do(store, nuspace.run.end(c, ca, EXIT_FAILED, "boom"))
    await do(store, nuspace.run.end(r, await store.read(runs[r].attempt), EXIT_OK))
    assert await store.read(runs[r].exit) == EXIT_OK
    assert await store.read(runs[r].failed_children.extract()) == {"c1": True}


async def test_end_after_a_restart_leaves_the_run_pending_and_live(running):
    store, r = running
    a = await store.read(runs[r].attempt)
    await do(store, nuspace.run.restart(r))
    await do(store, nuspace.run.end(r, a, EXIT_INTERRUPTED))
    assert await state(store, r) == STATE_PENDING
    assert await store.read(idx.live.contains(r)) is True
    # The next attempt, on the same Run, under the new token.
    token = await store.read(runs[r].token)
    b = await begin(store, r, ran=token)
    assert (b != a, await state(store, r)) == (True, STATE_RUNNING)
    assert len(await store.read(runs[r].attempts.extract())) == 1


async def test_the_attempts_ring_keeps_the_last_ones(running):
    store, r = running
    for _ in range(ATTEMPTS_CAP + 2):
        a = await store.read(runs[r].attempt)
        await do(store, nuspace.run.restart(r) >> nuspace.run.end(r, a, EXIT_INTERRUPTED))
        await begin(store, r, ran=await store.read(runs[r].token))
    ring = await store.read(runs[r].attempts.extract())
    assert len(ring) == ATTEMPTS_CAP
    assert all(exit == EXIT_INTERRUPTED for _, _, _, exit in ring)


async def test_settle_ends_a_live_attempt_or_records_one_that_never_began(running):
    store, r = running
    c1 = await child(store, r, "c1")
    a = await begin(store, c1, version=1, ran="")
    await do(store, nuspace.run.settle(c1, version=1, ran="", exit=EXIT_FAILED, error="gone"))
    row = await store.read(runs[c1].extract())
    assert (row["attempt"], row["exit"], row["error"], row["state"]) == (
        a,
        EXIT_FAILED,
        "gone",
        STATE_ENDED,
    )
    # Never began: an attempt recorded, ended, its ring entry too.
    c2 = await child(store, r, "c2")
    await do(store, nuspace.run.settle(c2, version=3, ran="t", exit=EXIT_FAILED))
    row = await store.read(runs[c2].extract())
    assert (row["version"], row["ran"], row["exit"]) == (3, "t", EXIT_FAILED)
    assert len(row["attempts"]) == 1
    assert await store.read(runs[r].live_children.extract()) == {}
    assert await store.read(runs[r].failed_children.extract()) == {"c1": True, "c2": True}
    # Ended under the same version and token already: kept.
    await do(store, nuspace.run.settle(c2, version=3, ran="t", exit=EXIT_OK))
    assert await store.read(runs[c2].exit) == EXIT_FAILED


async def test_end_refuses_an_unknown_exit(running):
    store, r = running
    a = await store.read(runs[r].attempt)
    with pytest.raises(Refused, match="exit"):
        await do(store, nuspace.run.end(r, a, "fine"))
    with pytest.raises(Refused, match="exit"):
        await do(store, nuspace.run.end(r, a, nu.Str("fine")))
    with pytest.raises(Refused, match="exit"):
        await do(store, nuspace.run.settle(r, version=1, ran="", exit="maybe"))


# --- control ------------------------------------------------------------------------


async def test_interrupt_writes_on_a_running_run_only(plane):
    store = plane
    r = await run_of(store)
    await do(store, nuspace.run.interrupt(r))
    assert await store.read(runs[r].interrupt_at.exists()) is False
    await begin(store, r)
    await do(store, nuspace.run.interrupt(r))
    row = await store.read(runs[r].extract())
    assert row["interrupt_at"] >= row["started_at"]
    # A new attempt clears it.
    await begin(store, r)
    assert await store.read(runs[r].interrupt_at.exists()) is False
    with pytest.raises(Missing):
        await do(store, nuspace.run.interrupt("nope"))


async def test_stop_marks_it_and_at_top_level_sets_the_kill(running):
    store, r = running
    await do(store, nuspace.run.stop(r, grace=30.0))
    row = await store.read(runs[r].extract())
    assert row["kill_at"] == pytest.approx(row["stopped_at"] + 30.0)
    assert row["state"] == STATE_RUNNING
    # The first stop stays; an earlier kill_at wins.
    await do(store, nuspace.run.kill(r))
    killed = await store.read(runs[r].kill_at)
    assert killed < row["kill_at"]
    await do(store, nuspace.run.stop(r, grace=60.0))
    assert await store.read(runs[r].kill_at) == killed
    assert await store.read(runs[r].stopped_at) == row["stopped_at"]
    # A child stops with no kill.
    c = await child(store, r)
    await begin(store, c)
    await do(store, nuspace.run.stop(c))
    row = await store.read(runs[c].extract())
    assert ("stopped_at" in row, "kill_at" in row, row["state"]) == (True, False, STATE_RUNNING)
    for op in (nuspace.run.stop, nuspace.run.kill, nuspace.run.restart):
        with pytest.raises(Missing):
            await do(store, op("nope"))


async def test_stop_and_kill_revoke_a_pending_run(plane):
    store = plane
    for op in (nuspace.run.stop, nuspace.run.kill):
        r = await run_of(store)
        await do(store, op(r))
        row = await store.read(runs[r].extract())
        assert (row["exit"], row["state"], row["attempts"]) == (EXIT_REVOKED, STATE_ENDED, [])
        assert "kill_at" not in row
        assert await store.read(idx.live.contains(r)) is False


async def test_kill_refuses_a_child(running):
    store, r = running
    c = await child(store, r)
    with pytest.raises(Refused, match="child"):
        await do(store, nuspace.run.kill(c))


async def test_a_child_stopped_before_it_started_stays_stopped_until_a_restart(running):
    store, r = running
    c = await child(store, r)
    await do(store, nuspace.run.stop(c))
    assert (await state(store, c), await store.read(runs[c].exit)) == (STATE_ENDED, EXIT_REVOKED)
    assert await begin(store, c) == ""
    await do(store, nuspace.run.restart(c))
    assert await state(store, c) == STATE_PENDING
    assert await begin(store, c, ran=await store.read(runs[c].token)) != ""


async def test_restart_on_a_child_with_no_run_yet_ensures_it_in_one_commit(running):
    store, r = running
    await do(store, nuspace.run.ensure_child(r, "c1", into=MADE) >> nuspace.run.restart(MADE))
    c = await store.read(nuspace.run.child_of(r, "c1"))
    row = await store.read(runs[c].extract())
    assert (row["state"], row["token"].startswith("t_")) == (STATE_PENDING, True)


async def test_restart_puts_an_ended_run_back_in_live_with_no_new_record(running):
    store, r = running
    await do(store, nuspace.run.stop(r))
    await do(store, nuspace.run.end(r, await store.read(runs[r].attempt), EXIT_INTERRUPTED))
    assert await store.read(idx.live.contains(r)) is False
    await do(store, nuspace.run.restart(r))
    row = await store.read(runs[r].extract())
    assert row["state"] == STATE_PENDING
    assert all(k not in row for k in ("stopped_at", "kill_at"))
    assert await store.read(idx.live.contains(r)) is True
    assert await store.read(idx.live_by_node["p"].ids.contains(r)) is True
    assert await store.read(nu.list(idx.history["p"].ids.keys())) == [r]
    assert await store.read(nu.list(Space.runs.keys())) == [r]


async def test_asks_on_an_ended_run_are_no_ops(running):
    store, r = running
    await do(store, nuspace.run.end(r, await store.read(runs[r].attempt), EXIT_OK))
    await do(store, nuspace.run.interrupt(r) >> nuspace.run.kill(r) >> nuspace.run.stop(r))
    row = await store.read(runs[r].extract())
    assert all(k not in row for k in ("interrupt_at", "kill_at", "stopped_at"))
    assert row["exit"] == EXIT_OK


async def test_wait_returns_once_the_run_ended(running):
    store, r = running
    a = await store.read(runs[r].attempt)
    ender = nu.Delay(0.05) >> nuspace.atomic(nuspace.run.end(r, a, EXIT_OK))
    await store.run(nu.Timeout(5, nuspace.bracketed(nuspace.run.wait(r)) | ender))
    # Already ended: at once.
    await store.run(nu.Timeout(5, nuspace.bracketed(nuspace.run.wait(r))))
    with pytest.raises(Missing):
        await store.run(nuspace.bracketed(nuspace.run.wait("nope")))


async def test_wait_spans_a_restart(running):
    store, r = running
    a = await store.read(runs[r].attempt)
    restarted = nuspace.run.restart(r) >> nuspace.run.end(r, a, EXIT_INTERRUPTED)
    await do(store, restarted)
    waited = nuspace.bracketed(nuspace.run.wait(r))
    with pytest.raises(TimeoutError):
        await store.run(nu.Timeout(0.2, waited))


# --- top-level reads ----------------------------------------------------------------


async def test_live_by_holds_the_live_runs_one_asker_added(plane):
    store = plane
    mine = await run_of(store, by="nav")
    other = await run_of(store, by="init")
    late = await run_of(store, nuspace.Cell.from_id("q"), by="nav")
    assert await store.read(nuspace.run.live_by("nav")) == [mine, late]
    await do(store, nuspace.run.stop(mine))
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


async def test_any_live_raises_on_a_missing_node_and_reads_false_on_one_never_run(plane):
    store = plane
    assert await store.read(nuspace.run.any_live("p")) is False
    with pytest.raises(Missing):
        await store.read(nuspace.run.any_live("nope"))


async def test_on_live_change_fires_on_add(plane):
    store = plane
    writer = (
        nu.Delay(0.05) >> nuspace.atomic(nuspace.run.add(nuspace.Cell.from_id("p"))) >> nu.Park()
    )
    for watch in (nuspace.run.on_live_change(), nuspace.run.on_live_change(cell="p")):
        await store.run(nu.Timeout(5, nu.Race(nu.ReactOnce(nuspace.atomic(watch)), writer)))
