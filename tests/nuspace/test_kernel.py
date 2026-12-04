"""The dispatcher with real carriers, headless: runs start, end, get interrupted, killed, reaped.

One kernel for the module, on a throwaway space, with two spares: every
test makes its own plane, with a test copy of a core prog (``async``: every
cell a task in the run's process; ``mp``: every cell in a process of its
own), writes what it wants through ops, and polls the store until the
dispatcher and the prog have made it true. Reap and close are tested on a
bare store, and reap after a real crash of a host process.

Ported from the plane run kernel tests: a plane run is a run, a cell run
an exec. The backend contract, placement and misbehaving-backend tests
went with ``kernel/backends`` (placement is the prog's, through pools);
the env tests became the rule tests: rules by class in ``load``, the run's
env inherited by every child, the ``.web`` rule headless.
"""

from __future__ import annotations

import asyncio
import contextlib
import importlib
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest
import pytest_asyncio
from _support.kernel import (
    ASYNC,
    BLOCKS,
    CRASHES,
    FOREVER,
    MP,
    PATH,
    PID,
    RAISES,
    READS_TAG,
    SET_42,
    Kernel,
    Tick,
    cell_of,
    ended,
    live,
    only_cell,
    opened,
    texts,
    workers_named,
)
from _support.kernel_rules import Boom, Mark, Tagged, Trail
from _support.made import MADE

import nu
import nuspace
import nustd.kv
from nu.lang import is_null
from nuspace import system
from nuspace.kernel import CLOSED, LEFT_OVER, ORPHAN, close, reap, rule_list
from nuspace.shapes import (
    EXIT_FAILED,
    EXIT_INTERRUPTED,
    EXIT_KILLED,
    EXIT_LOST,
    EXIT_OK,
    ROOT,
    Space,
    State,
)
from nuspace.space.local.session import web_rules


module_loop = pytest.mark.asyncio(loop_scope="module")

#: The reap module itself: the package's ``reap`` name is the function.
reap_module = importlib.import_module("nuspace.kernel.reap")

#: A deadline for waits a loaded machine stretches. Met early, it costs nothing.
SLOW = 20.0

_live = Space.run_indexes.live

#: Where no web ever answers: the ``.web`` rule fails a cell it wraps.
_NO_WEB = str(Path(tempfile.gettempdir()) / "nuspace-kernel-no-web" / "session.addr")

#: The module kernel's rules: the web device's and a test device's first, the assembly's on top.
RULES = rule_list(
    [web_rules(_NO_WEB, ""), {".tagged": Tagged(), ".marked": Mark("d")}],
    {".late": Mark("L"), ".marked": Mark("M"), ".boom": Boom()},
)


def tick(cell: str) -> nu.Nu:
    return nuspace.at.id(cell).state(Tick)


@pytest_asyncio.fixture(loop_scope="module", scope="module")
async def space():
    k = await opened(spares=2, rules=RULES)
    yield k
    await k.close()


async def live_cell(space, r: str, cell: str) -> dict:
    """The run row once the cell's exec is live."""
    return await space.run_row(r, lambda x: live(cell_of(x, cell)), SLOW)


async def all_live(space, r: str, *cells: str) -> dict:
    return await space.run_row(r, lambda x: all(live(cell_of(x, c)) for c in cells), SLOW)


async def gone_from_live(space, r: str) -> None:
    held = await space.live()
    assert r not in held["live"]
    assert all(r not in v.get("ids", {}) for v in held["live_by_node"].values())
    assert await space.read(nu.Not(Space.execs[r].live)) is True


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    # A zombie child counts as gone: reaped by the pool's reader.
    with contextlib.suppress(OSError):
        return Path(f"/proc/{pid}/stat").read_text().split()[2] != "Z"
    return True


async def _all_gone(pids: list[int]) -> None:
    deadline = time.monotonic() + SLOW
    while any(_alive(pid) for pid in pids):
        assert time.monotonic() < deadline, f"still up: {[p for p in pids if _alive(p)]}"
        await asyncio.sleep(0.05)


async def pid_of(k: Kernel, cell: str) -> int:
    """The process a :data:`PID` cell runs in, once it wrote it."""
    return await k.until(lambda: k.read(tick(cell).n.fallback(0)), bool, SLOW)


# --- Runs ------------------------------------------------------------------------------


@pytest.mark.parametrize("backend", ["async", "mp"])
@module_loop
async def test_a_plane_runs_and_ends_when_its_cells_are_done(space, backend):
    p, (a, b) = await space.plane(SET_42, SET_42, backend=backend)
    r = await space.start(p, by="test")
    row = await space.run_row(r, ended, SLOW)
    assert (row["exit"], row["error"], row["by"]) == (EXIT_OK, "", "test")
    assert [c["key"] for c in row["cells"]] == sorted([a, b])
    assert all(c["exit"] == EXIT_OK for c in row["cells"])
    assert all(c["started_at"] <= c["ended_at"] for c in row["cells"])
    assert row["started_at"] <= row["ended_at"]
    assert row["cell"] == [ROOT, p]
    for cell in (a, b):
        assert await space.read(tick(cell).n) == 42
    await gone_from_live(space, r)
    # The carrier the dispatcher hosted it on is on the record, a pool handle.
    assert (row["carrier"]["kind"], row["carrier"]["pid"] > 0) == ("mp", True)


@module_loop
async def test_a_cell_runs_on_its_own(space):
    """A run of a leaf cell: its prog is the run's, no plane in between."""
    _, (c,) = await space.plane(SET_42)
    r = await space.start(c)
    row = await space.run_row(r, ended, SLOW)
    assert (row["exit"], row["cells"]) == (EXIT_OK, [])
    assert await space.read(tick(c).n) == 42


@module_loop
async def test_a_plane_with_no_cells_ends_at_once(space):
    p, _ = await space.plane()
    r = await space.start(p)
    row = await space.run_row(r, ended, SLOW)
    assert (row["exit"], row["cells"]) == (EXIT_OK, [])


@module_loop
async def test_a_failing_cell_records_why_and_fails_the_run(space):
    p, _ = await space.plane(RAISES)
    r = await space.start(p)
    row = await space.run_row(r, ended, SLOW)
    x = only_cell(row)
    assert (row["exit"], x["exit"]) == (EXIT_FAILED, EXIT_FAILED)
    assert "boom" in x["error"]
    assert any("boom" in t for t in texts(x, "stderr"))


@module_loop
async def test_a_failing_plane_prog_fails_the_run(space):
    p, _ = await space.plane(SET_42, prog=RAISES)
    r = await space.start(p)
    row = await space.run_row(r, ended, SLOW)
    assert (row["exit"], row["cells"]) == (EXIT_FAILED, [])
    assert "boom" in row["error"]
    assert any("boom" in t for t in texts(row, "stderr"))


@pytest.mark.parametrize("backend", ["async", "mp"])
@module_loop
async def test_output_lands_on_the_exec(space, backend):
    p, (c,) = await space.plane(FOREVER, backend=backend)
    r = await space.start(p)
    row = await space.run_row(r, lambda x: "tick" in texts(cell_of(x, c)), SLOW)
    assert texts(cell_of(row, c), "stdout")[:2] == ["built", "tick"]
    await space.do(nuspace.run.kill(r))
    await space.run_row(r, ended, SLOW)


@pytest.mark.parametrize("backend", ["async", "mp"])
@module_loop
async def test_one_failing_cell_does_not_stop_its_siblings(space, backend):
    p, (steady, bad, ok) = await space.plane(FOREVER, RAISES, SET_42, backend=backend)
    r = await space.start(p)
    row = await space.run_row(
        r,
        lambda x: ended(cell_of(x, bad)) and ended(cell_of(x, ok)) and live(cell_of(x, steady)),
        SLOW,
    )
    assert (cell_of(row, bad)["exit"], cell_of(row, ok)["exit"]) == (EXIT_FAILED, EXIT_OK)
    assert not ended(row)
    await space.do(nuspace.run.interrupt(r))
    row = await space.run_row(r, ended, SLOW)
    assert cell_of(row, steady)["exit"] == EXIT_INTERRUPTED
    assert row["exit"] == EXIT_FAILED


# --- Execs: interrupt, reload, restart, stop -----------------------------------------------


@module_loop
async def test_exec_interrupt_ends_the_exec_and_then_the_run(space):
    p, (c,) = await space.plane(FOREVER)
    r = await space.start(p)
    await live_cell(space, r, c)
    await space.do(nuspace.execs.interrupt(r, c))
    row = await space.run_row(r, ended, SLOW)
    assert (only_cell(row)["exit"], only_cell(row)["error"]) == (EXIT_INTERRUPTED, "")
    # Nobody interrupted the run: it ran out of live cells.
    assert row["exit"] == EXIT_OK


@pytest.mark.parametrize("backend", ["async", "mp"])
@module_loop
async def test_a_prog_edit_reloads_only_that_cell(space, backend):
    """What the reload plane did: the edited cell restarts on its new prog, its sibling runs on."""
    p, (c, other) = await space.plane(FOREVER, FOREVER, backend=backend)
    r = await space.start(p)
    row = await all_live(space, r, c, other)
    first, sibling = cell_of(row, c), cell_of(row, other)
    assert first["version"] == 1
    await space.do(nuspace.cell.set_prog(c, FOREVER.replace("tick", "tock")))
    row = await space.run_row(r, lambda x: "tock" in texts(cell_of(x, c)), SLOW)
    second = cell_of(row, c)
    assert (second["version"], live(second)) == (2, True)
    assert second["attempt"] != first["attempt"]
    assert cell_of(row, other)["attempt"] == sibling["attempt"]
    assert not ended(row)
    await space.do(nuspace.run.kill(r))
    row = await space.run_row(r, ended, SLOW)
    assert (row["exit"], cell_of(row, c)["exit"]) == (EXIT_KILLED, EXIT_KILLED)


@module_loop
async def test_a_cell_added_to_a_live_run_starts_in_it(space):
    p, (keep,) = await space.plane(FOREVER)
    r = await space.start(p)
    await live_cell(space, r, keep)
    c = await space.made(nuspace.cell.add(p, SET_42, into=MADE))
    row = await space.run_row(r, lambda x: ended(cell_of(x, c)), SLOW)
    assert cell_of(row, c)["exit"] == EXIT_OK
    assert await space.read(tick(c).n) == 42
    await space.do(nuspace.run.kill(r))
    await space.run_row(r, ended, SLOW)


@module_loop
async def test_a_restart_runs_one_cell_again(space):
    """A failed cell restarted and ok: the run ends ok, the failure replaced."""
    p, (keep, c) = await space.plane(FOREVER, RAISES)
    r = await space.start(p)
    await space.run_row(r, lambda x: cell_of(x, c).get("exit") == EXIT_FAILED, SLOW)
    assert await space.read(Space.execs[r].failed.extract()) == {c: True}
    kept = cell_of(await live_cell(space, r, keep), keep)["attempt"]
    await space.do(nuspace.cell.set_prog(c, SET_42))
    await space.run_row(r, lambda x: cell_of(x, c).get("exit") == EXIT_OK, SLOW)
    assert await space.read(Space.execs[r].failed.extract()) == {}
    # A restart token alone runs it again, on the same prog.
    before = cell_of(await space.row(r), c)["attempt"]
    await space.do(nuspace.execs.restart(r, c))
    row = await space.run_row(
        r, lambda x: cell_of(x, c)["attempt"] != before and ended(cell_of(x, c)), SLOW
    )
    assert cell_of(row, c)["exit"] == EXIT_OK
    assert cell_of(row, keep)["attempt"] == kept
    await space.do(nuspace.execs.interrupt(r, keep))
    row = await space.run_row(r, ended, SLOW)
    assert row["exit"] == EXIT_OK


@module_loop
async def test_a_stopped_cell_ends_and_stays_down_until_restarted(space):
    p, (a, b) = await space.plane(FOREVER, FOREVER)
    r = await space.start(p)
    await all_live(space, r, a, b)
    await space.do(nuspace.execs.stop(r, a))
    row = await space.run_row(r, lambda x: ended(cell_of(x, a)), SLOW)
    assert cell_of(row, a)["exit"] == EXIT_INTERRUPTED
    assert live(cell_of(row, b))
    await asyncio.sleep(0.5)
    assert ended(cell_of(await space.row(r), a))
    await space.do(nuspace.execs.restart(r, a))
    await live_cell(space, r, a)
    # Stopped and over, every cell: the run is over too.
    await space.do(nuspace.execs.stop(r, a) >> nuspace.execs.stop(r, b))
    row = await space.run_row(r, ended, SLOW)
    assert row["exit"] == EXIT_OK


@pytest.mark.parametrize("how", ["interrupt", "stop", "remove"])
@module_loop
async def test_a_failed_cell_fails_the_run_even_when_it_is_interrupted(space, how):
    """Failed wins over interrupted: a policy restarting failed runs must see the failure."""
    p, (keep, c) = await space.plane(FOREVER, RAISES)
    r = await space.start(p)
    await space.run_row(r, lambda x: cell_of(x, c).get("exit") == EXIT_FAILED, SLOW)
    await live_cell(space, r, keep)
    asked = {
        "interrupt": nuspace.run.interrupt(r),
        "stop": nuspace.run.stop(r),
        "remove": nuspace.cell.remove(p),
    }[how]
    await space.do(asked)
    row = await space.run_row(r, ended, SLOW)
    assert (cell_of(row, keep)["exit"], cell_of(row, c)["exit"]) == (EXIT_INTERRUPTED, EXIT_FAILED)
    assert row["exit"] == EXIT_FAILED
    await gone_from_live(space, r)


@module_loop
async def test_a_run_started_before_its_arm_is_born_ends_failed(space):
    """Started by an arm that is gone, nothing hosts it: the dispatcher ends it."""
    p, _ = await space.plane(FOREVER)
    # One commit: the run lands in the live set started already.
    await space.do(nuspace.run.add(p, into=MADE) >> nuspace.run.start(nu.Str(MADE)))
    r = await space.run(MADE)
    row = await space.run_row(r, ended, SLOW)
    assert (row["exit"], row["error"]) == (EXIT_FAILED, ORPHAN)


@module_loop
async def test_run_interrupt_ends_every_exec(space):
    p, (a, b) = await space.plane(FOREVER, FOREVER)
    r = await space.start(p)
    await all_live(space, r, a, b)
    await space.do(nuspace.run.interrupt(r))
    row = await space.run_row(r, ended, SLOW)
    assert [c["exit"] for c in row["cells"]] == [EXIT_INTERRUPTED, EXIT_INTERRUPTED]
    assert row["exit"] == EXIT_INTERRUPTED


@module_loop
async def test_a_removed_cell_gets_its_exec_interrupted(space):
    p, (a, b) = await space.plane(FOREVER, FOREVER)
    r = await space.start(p)
    await all_live(space, r, a, b)
    await space.do(nuspace.cell.remove(a))
    row = await space.run_row(r, lambda x: ended(cell_of(x, a)), SLOW)
    assert cell_of(row, a)["exit"] == EXIT_INTERRUPTED
    assert live(cell_of(row, b))
    assert not ended(row)
    await space.do(nuspace.run.kill(r))
    await space.run_row(r, ended, SLOW)


@module_loop
async def test_a_transferred_cell_gets_its_exec_on_the_old_plane_interrupted(space):
    p, (a, b) = await space.plane(FOREVER, FOREVER)
    q, _ = await space.plane()
    r = await space.start(p)
    await all_live(space, r, a, b)
    await space.do(nuspace.cell.transfer(a, q))
    row = await space.run_row(r, lambda x: ended(cell_of(x, a)), SLOW)
    assert cell_of(row, a)["exit"] == EXIT_INTERRUPTED
    assert live(cell_of(row, b))
    await space.do(nuspace.run.kill(r))
    await space.run_row(r, ended, SLOW)


@module_loop
async def test_a_removed_plane_gets_its_run_stopped(space):
    p, (a, b) = await space.plane(FOREVER, FOREVER)
    r = await space.start(p)
    await all_live(space, r, a, b)
    await space.do(nuspace.cell.remove(p))
    row = await space.run_row(r, ended, SLOW)
    assert row["exit"] == EXIT_INTERRUPTED
    assert [c["exit"] for c in row["cells"]] == [EXIT_INTERRUPTED, EXIT_INTERRUPTED]
    assert "kill_at" in row


@module_loop
async def test_a_run_under_a_removed_plane_gets_stopped(space):
    """The chain passes a stamp above the run's own entry: the removal took it along."""
    outer, _ = await space.plane()
    p, (a,) = await space.plane(FOREVER, parent=outer)
    r = await space.start(p)
    await live_cell(space, r, a)
    await space.do(nuspace.cell.remove(outer))
    row = await space.run_row(r, ended, SLOW)
    assert (row["exit"], "kill_at" in row) == (EXIT_INTERRUPTED, True)


# --- Rules and env ---------------------------------------------------------------------


def trail(cell: str) -> nu.Nu:
    return nuspace.at.id(cell).state(Trail).s.fallback("")


async def classed(space, plane: str, prog: str, *classes: str) -> str:
    """A cell of ``plane`` with ``classes``: its id."""
    return await space.made(nuspace.cell.add(plane, prog, classes=list(classes), into=MADE))


@module_loop
async def test_rules_match_a_cells_classes_only(space):
    p, (bare,) = await space.plane(SET_42)
    marked = await classed(space, p, SET_42, "marked")
    r = await space.start(p)
    assert (await space.run_row(r, ended, SLOW))["exit"] == EXIT_OK
    assert await space.read(trail(marked)) == "Md"
    assert await space.read(trail(bare)) == ""


@module_loop
async def test_device_rules_go_innermost_then_the_assemblys_in_declared_order(space):
    """``.marked`` (device d), ``.late`` (assembly L), ``.marked`` (assembly M): M(L(d(prog)))."""
    p, _ = await space.plane()
    c = await classed(space, p, SET_42, "late", "marked")
    r = await space.start(p)
    assert (await space.run_row(r, ended, SLOW))["exit"] == EXIT_OK
    # The outermost runs first: M, then L, then d, then the prog.
    assert await space.read(trail(c)) == "MLd"
    assert await space.read(tick(c).n) == 42


@pytest.mark.parametrize("backend", ["async", "mp"])
@module_loop
async def test_the_runs_env_reaches_every_child_wherever_it_runs(space, backend):
    p, _ = await space.plane(backend=backend)
    a = await classed(space, p, READS_TAG, "tagged")
    q, _ = await space.plane(parent=p, prog=MP)
    b = await classed(space, q, READS_TAG, "tagged")
    r = await space.start(p, env={"tag": "inner"})
    row = await space.run_row(r, ended, SLOW)
    assert row["exit"] == EXIT_OK, row
    assert row["env"] == {"tag": "inner"}
    assert await space.read(tick(a).s) == "inner"
    assert await space.read(tick(b).s) == "inner"


@module_loop
async def test_a_parent_overrides_part_of_the_env_for_its_children(space):
    prog = "\n".join(
        [
            "import nu",
            "import nuspace",
            "def out():",
            "    over = nuspace.supervise(env={'tag': 'over'})",
            "    return nu.Race(over, nuspace.until_no_live_runs())",
        ]
    )
    p, _ = await space.plane(prog=prog)
    c = await classed(space, p, READS_TAG, "tagged")
    r = await space.start(p, env={"tag": "inner", "other": {"x": 1}})
    assert (await space.run_row(r, ended, SLOW))["exit"] == EXIT_OK
    assert await space.read(tick(c).s) == "over"


@module_loop
async def test_a_missing_env_means_no_wrap(space):
    """No ``tag`` in the env: the rule leaves the prog bare, so a read of its frame fails."""
    p, _ = await space.plane()
    ok = await classed(space, p, SET_42, "tagged")
    reads = await classed(space, p, READS_TAG, "tagged")
    r = await space.start(p)
    row = await space.run_row(r, ended, SLOW)
    assert cell_of(row, ok)["exit"] == EXIT_OK
    assert cell_of(row, reads)["exit"] == EXIT_FAILED
    assert await space.read(tick(ok).n) == 42


@module_loop
async def test_a_rule_that_raises_fails_the_cell_only(space):
    p, (keep,) = await space.plane(SET_42)
    c = await classed(space, p, SET_42, "boom")
    r = await space.start(p)
    row = await space.run_row(r, ended, SLOW)
    assert (row["exit"], cell_of(row, keep)["exit"]) == (EXIT_FAILED, EXIT_OK)
    assert (cell_of(row, c)["exit"], "rule boom" in cell_of(row, c)["error"]) == (EXIT_FAILED, True)


@module_loop
async def test_a_web_cell_runs_headless_with_no_tab_in_its_env(space):
    """The ``.web`` rule wraps only a run asked from a tab: from init, an agent or a test it runs bare."""
    p, _ = await space.plane()
    c = await classed(space, p, SET_42, "web")
    r = await space.start(p)
    row = await space.run_row(r, ended, SLOW)
    assert (row["exit"], cell_of(row, c)["exit"]) == (EXIT_OK, EXIT_OK)
    assert await space.read(tick(c).n) == 42
    # From a tab, the rule asks where web is: none answers here, so the cell fails saying so.
    r2 = await space.start(p, env={"web": {"sid": "t1", "pane": "x"}})
    row = await space.run_row(r2, ended, SLOW)
    assert cell_of(row, c)["exit"] == EXIT_FAILED
    assert "No web runs on this space" in cell_of(row, c)["error"]


@module_loop
async def test_a_run_restarts_under_its_new_chain_when_a_plane_above_moves(space):
    """A transfer above the run's cell: Run.cell re-resolved, the body born again there, paths follow."""
    outer, _ = await space.plane()
    p, (c,) = await space.plane(PATH, parent=outer)
    target, _ = await space.plane()
    r = await space.start(p)
    first = cell_of(await live_cell(space, r, c), c)
    before = await space.until(lambda: space.read(tick(c).s.fallback("")), bool, SLOW)
    await space.do(nuspace.cell.transfer(outer, target))
    moved = [ROOT, target, outer, p]
    row = await space.run_row(r, lambda x: x["cell"] == moved, SLOW)
    assert not ended(row)
    path = await space.read(nuspace.at.id(c).path)
    after = await space.until(lambda: space.read(tick(c).s), lambda s: s == path, SLOW)
    assert after != before
    row = await space.run_row(
        r, lambda x: live(cell_of(x, c)) and cell_of(x, c)["attempt"] != first["attempt"], SLOW
    )
    assert cell_of(row, c)["cell"] == [*moved, c]
    await space.do(nuspace.run.kill(r))
    await space.run_row(r, ended, SLOW)


@module_loop
async def test_a_run_of_a_moved_plane_itself_follows_it(space):
    p, (c,) = await space.plane(PATH)
    target, _ = await space.plane()
    r = await space.start(p)
    await live_cell(space, r, c)
    await space.do(nuspace.cell.transfer(p, target))
    await space.run_row(r, lambda x: x["cell"] == [ROOT, target, p], SLOW)
    path = await space.read(nuspace.at.id(c).path)
    await space.until(lambda: space.read(tick(c).s), lambda s: s == path, SLOW)
    await space.do(nuspace.run.kill(r))
    await space.run_row(r, ended, SLOW)


# --- Stop and kill -------------------------------------------------------------------


@module_loop
async def test_run_stop_interrupts_a_cell_that_listens(space):
    p, (c,) = await space.plane(FOREVER)
    r = await space.start(p)
    await live_cell(space, r, c)
    started = time.monotonic()
    await space.do(nuspace.run.stop(r))
    await space.run(nuspace.bracketed(nuspace.run.wait(r)))
    assert time.monotonic() - started < 5
    row = await space.row(r)
    assert (row["exit"], only_cell(row)["exit"]) == (EXIT_INTERRUPTED, EXIT_INTERRUPTED)


async def blocking(k: Kernel, cell: str) -> None:
    """Wait until a :data:`BLOCKS` cell wrote its state: from there its loop is held."""
    state = State.nodes[cell].extract()
    await k.until(lambda: k.read(state), lambda s: not is_null(s) and s.get("n") == 1, SLOW)


@pytest.mark.parametrize("backend", ["async", "mp"])
@module_loop
async def test_run_stop_kills_after_the_grace(space, backend):
    p, (c,) = await space.plane(BLOCKS, backend=backend)
    r = await space.start(p)
    await live_cell(space, r, c)
    await blocking(space, c)
    started = time.monotonic()
    await space.do(nuspace.run.stop(r, grace=1.0))
    row = await space.run_row(r, ended, SLOW)
    assert time.monotonic() - started >= 0.9
    assert (row["exit"], only_cell(row)["exit"]) == (EXIT_KILLED, EXIT_KILLED)
    await _all_gone([row["carrier"]["pid"]])


@module_loop
async def test_a_kill_at_moved_earlier_restarts_the_wait(space):
    """A stop with a long grace, then a kill: the kill does not wait out the grace."""
    p, (c,) = await space.plane(BLOCKS)
    r = await space.start(p)
    await live_cell(space, r, c)
    await blocking(space, c)
    await space.do(nuspace.run.stop(r, grace=600.0))
    await asyncio.sleep(0.3)
    assert not ended(await space.row(r))
    started = time.monotonic()
    await space.do(nuspace.run.kill(r))
    row = await space.run_row(r, ended, SLOW)
    assert time.monotonic() - started < SLOW
    assert (row["exit"], only_cell(row)["exit"]) == (EXIT_KILLED, EXIT_KILLED)


@pytest.mark.parametrize("backend", ["async", "mp"])
@module_loop
async def test_run_kill_tears_the_run_down(space, backend):
    p, (a, b) = await space.plane(PID, PID, backend=backend)
    r = await space.start(p)
    row = await all_live(space, r, a, b)
    pids = [row["carrier"]["pid"], await pid_of(space, a), await pid_of(space, b)]
    await space.do(nuspace.run.kill(r))
    row = await space.run_row(r, ended, SLOW)
    assert row["exit"] == EXIT_KILLED
    assert [c["exit"] for c in row["cells"]] == [EXIT_KILLED, EXIT_KILLED]
    await gone_from_live(space, r)
    await _all_gone(pids)


# --- Nesting: a plane inside a plane, two processes down ---------------------------------


@module_loop
async def test_interrupt_reaches_a_leaf_two_processes_down(space):
    """Kernel, the run's carrier, a child plane's carrier, its leaf's carrier: one interrupt."""
    p, _ = await space.plane(backend="mp")
    q, (leaf,) = await space.plane(PID, parent=p, prog=MP)
    r = await space.start(p)
    key = f"{q}/{leaf}"
    await space.run_row(r, lambda x: live(cell_of(x, key)) and live(cell_of(x, q)), SLOW)
    assert cell_of(await space.row(r), key)["cell"] == [ROOT, p, q, leaf]
    pid = await pid_of(space, leaf)
    assert pid not in (os.getpid(), (await space.row(r))["carrier"]["pid"])
    await space.do(nuspace.run.interrupt(r))
    row = await space.run_row(r, ended, SLOW)
    assert row["exit"] == EXIT_INTERRUPTED
    assert (cell_of(row, q)["exit"], cell_of(row, key)["exit"]) == (EXIT_INTERRUPTED,) * 2
    await _all_gone([pid])


@module_loop
async def test_kill_reaches_a_leaf_two_processes_down(space):
    """A leaf that never listens, below a child plane: it dies with the run's carrier."""
    p, _ = await space.plane(backend="mp")
    q, (stuck, leaf) = await space.plane(BLOCKS, PID, parent=p, prog=MP)
    r = await space.start(p)
    key = f"{q}/{leaf}"
    await space.run_row(r, lambda x: live(cell_of(x, key)), SLOW)
    await blocking(space, stuck)
    pid = await pid_of(space, leaf)
    await space.do(nuspace.run.kill(r))
    row = await space.run_row(r, ended, SLOW)
    assert row["exit"] == EXIT_KILLED
    assert (cell_of(row, key)["exit"], cell_of(row, f"{q}/{stuck}")["exit"]) == (EXIT_KILLED,) * 2
    await _all_gone([pid, row["carrier"]["pid"]])


# --- Crashes -------------------------------------------------------------------------


@module_loop
async def test_mp_a_crash_ends_only_that_exec(space):
    p, (steady, crash) = await space.plane(FOREVER, CRASHES, backend="mp")
    r = await space.start(p)
    row = await space.run_row(r, lambda x: ended(cell_of(x, crash)), SLOW)
    gone = cell_of(row, crash)
    assert gone["exit"] == EXIT_FAILED
    assert gone["error"].startswith("Worker exited")
    row = await live_cell(space, r, steady)
    assert not ended(row)
    await space.do(nuspace.run.kill(r))
    assert (await space.run_row(r, ended, SLOW))["exit"] == EXIT_KILLED


@module_loop
async def test_async_a_crash_ends_every_exec(space):
    p, (steady, crash) = await space.plane(FOREVER, CRASHES)
    r = await space.start(p)
    row = await space.run_row(r, ended, SLOW)
    assert row["exit"] == EXIT_FAILED
    assert row["error"].startswith("Worker exited")
    for cell in (steady, crash):
        assert cell_of(row, cell)["exit"] == EXIT_FAILED
        assert cell_of(row, cell)["error"].startswith("Worker exited")


_SHARED = """
import nu
import nustd.kv
import nuspace

class Shared(nu.Shape):
    ping = nustd.kv.IntRef.slot()
    pong = nustd.kv.IntRef.slot()

shared = nuspace.at("..").state(Shared)

def out():
    return nuspace.bracketed({})
"""

#: Wakes on the first ping it hears, and copies what it reads.
LISTENS = _SHARED.format("nu.ReactOnce(shared.ping.on_change(), shared.pong.set(shared.ping))")

#: Pings forever, every tenth of a second, so the listener hears one once it listens.
PINGS = _SHARED.format(
    "nu.ForeverDo(shared.ping.init(0) >> shared.ping.set(shared.ping + 1) >> nu.Delay(0.1))"
)


class Shared(nu.Shape):
    ping = nustd.kv.IntRef.slot()
    pong = nustd.kv.IntRef.slot()


@module_loop
async def test_two_processes_share_the_store_and_hear_each_others_writes(space):
    """Each carrier opens the stores itself: a write in one wakes a subscriber in the other."""
    p, (listens, pings) = await space.plane(LISTENS, PINGS, backend="mp")
    r = await space.start(p)
    row = await space.run_row(r, lambda x: ended(cell_of(x, listens)), SLOW)
    heard = cell_of(row, listens)
    assert (heard["exit"], heard["error"]) == (EXIT_OK, "")
    shared = nuspace.at.id(p).state(Shared)
    pong = await space.read(shared.pong)
    assert pong >= 1
    assert await space.read(shared.ping) >= pong
    await space.do(nuspace.run.stop(r))
    row = await space.run_row(r, ended, SLOW)
    assert cell_of(row, pings)["exit"] == EXIT_INTERRUPTED


@module_loop
async def test_closing_leaves_no_processes(space):
    k = await opened("nuspace-closing", spares=1)
    p, (c,) = await k.plane(PID, backend="mp")
    r = await k.start(p)
    await live_cell(k, r, c)
    pid = await pid_of(k, c)
    await k.close()
    deadline = time.monotonic() + 5
    while workers_named("nuspace-closing") and time.monotonic() < deadline:
        await asyncio.sleep(0.05)
    assert workers_named("nuspace-closing") == []
    await _all_gone([pid])


# --- Reap ------------------------------------------------------------------------------


async def _plane(store) -> None:
    await store.run(
        nuspace.atomic(
            nuspace.plane.add(ROOT, ASYNC, id="p", name="p")
            >> nuspace.cell.add("p", SET_42, id="c1", name="c1", fabrics=[])
            >> nuspace.cell.add("p", SET_42, id="c2", name="c2", fabrics=[])
        )
    )


async def _begun(store, r: str, cell: str) -> str:
    return await store.made(
        nuspace.atomic(
            nuspace.execs.begin(r, cell, [ROOT, "p", cell], version=1, ran="", into=MADE)
        )
    )


async def test_reap_ends_what_was_started_lost_and_keeps_the_asks(store, capfd):
    """A crash simulated in the store: records left live, as a kernel that died leaves them."""
    await _plane(store)
    r_live = await store.made(nuspace.atomic(nuspace.run.add("p", into=MADE)))
    await store.run(nuspace.atomic(nuspace.run.start(r_live, carrier={"kind": "mp", "pid": 1})))
    r_done = await store.made(nuspace.atomic(nuspace.run.add("p", into=MADE)))
    await store.run(nuspace.atomic(nuspace.run.end(r_done, EXIT_OK)))
    asked = await store.made(nuspace.atomic(nuspace.run.add("p", by="nav", into=MADE)))
    await _begun(store, r_live, "c1")
    await _begun(store, r_live, "c2")

    await store.run(reap())

    err = capfd.readouterr().err
    assert f"nuspace reap: run {r_live} of cell p was left live" in err
    assert asked not in err
    rec = await store.read(Space.runs[r_live].extract())
    assert (rec["exit"], rec["error"]) == (EXIT_LOST, LEFT_OVER)
    for c in ("c1", "c2"):
        x = await store.read(Space.execs[r_live].cells[c].extract())
        assert (x["exit"], x["error"]) == (EXIT_LOST, LEFT_OVER)
    assert (await store.read(Space.runs[r_done].exit)) == EXIT_OK
    # The ask was never started: it stays live and pending, nothing else does.
    rec = await store.read(Space.runs[asked].extract())
    assert "ended_at" not in rec and "started_at" not in rec
    assert await store.read(_live.extract()) == {asked: True}
    assert await store.read(Space.run_indexes.live_by_node["p"].ids.extract()) == {asked: True}
    # Live is usable again: a new run lands in it.
    r = await store.made(nuspace.atomic(nuspace.run.add("p", into=MADE)))
    assert sorted(await store.read(nu.list(_live.keys()))) == sorted([asked, r])


async def test_reap_on_a_clean_store_writes_nothing_and_says_nothing(store, capfd):
    await store.run(reap())
    assert capfd.readouterr().err == ""
    assert await store.read(nu.Not(_live)) is True


async def test_reap_clears_live_even_when_the_ends_fail(store, capfd):
    """An index naming a run whose row a half written op left inconsistent: live is cleared anyway."""
    await _plane(store)
    r = await store.made(nuspace.atomic(nuspace.run.add("p", into=MADE)))
    await store.run(nuspace.atomic(nuspace.run.start(r)))
    # The row lost its chain: run.end's index delete raises.
    await store.run(nuspace.atomic(Space.runs[r].cell.erase()))
    await store.run(reap())
    assert "could not end the leftovers" in capfd.readouterr().err
    assert await store.read(nu.Not(_live)) is True


async def test_reap_ends_the_leftovers_even_when_the_warnings_fail(store, capfd, monkeypatch):
    await _plane(store)
    r = await store.made(nuspace.atomic(nuspace.run.add("p", into=MADE)))
    await store.run(nuspace.atomic(nuspace.run.start(r)))
    monkeypatch.setattr(reap_module, "_warnings", lambda: nu.Raise("list boom"))
    await store.run(reap())
    assert "nuspace reap: could not list the leftovers: " in capfd.readouterr().err
    assert await store.read(Space.runs[r].exit) == EXIT_LOST
    assert await store.read(nu.Not(_live)) is True


# --- Close ------------------------------------------------------------------------------


async def _live_run(store) -> tuple[str, list[str]]:
    """A started run left live in the store, as a closing kernel finds it: two execs begun."""
    await _plane(store)
    r = await store.made(nuspace.atomic(nuspace.run.add("p", into=MADE)))
    await store.run(nuspace.atomic(nuspace.run.start(r)))
    return r, [await _begun(store, r, c) for c in ("c1", "c2")]


async def test_close_ends_what_is_live_interrupted_and_skips_what_ended(store, capfd):
    r, xs = await _live_run(store)
    await store.run(nuspace.atomic(nuspace.execs.end(r, "c2", xs[1], EXIT_OK)))

    await store.run(close())

    assert capfd.readouterr().err == ""
    rec = await store.read(Space.runs[r].extract())
    assert (rec["exit"], rec["error"]) == (EXIT_INTERRUPTED, CLOSED)
    x = await store.read(Space.execs[r].cells["c1"].extract())
    assert (x["exit"], x["error"]) == (EXIT_INTERRUPTED, CLOSED)
    assert await store.read(Space.execs[r].cells["c2"].exit) == EXIT_OK
    assert await store.read(nu.Not(_live)) is True


async def test_close_leaves_an_ask_pending(store):
    r, _ = await _live_run(store)
    asked = await store.made(nuspace.atomic(nuspace.run.add("p", by="nav", into=MADE)))
    await store.run(close())
    assert await store.read(Space.runs[r].exit) == EXIT_INTERRUPTED
    rec = await store.read(Space.runs[asked].extract())
    assert "ended_at" not in rec and "started_at" not in rec
    assert await store.read(nu.list(_live.keys())) == [asked]


async def test_close_ends_a_run_whose_exec_failed_failed(store):
    r, xs = await _live_run(store)
    await store.run(nuspace.atomic(nuspace.execs.end(r, "c1", xs[0], EXIT_FAILED, "boom")))
    await store.run(close())
    assert (await store.read(Space.runs[r].exit)) == EXIT_FAILED
    assert (await store.read(Space.execs[r].cells["c2"].exit)) == EXIT_INTERRUPTED


async def test_close_reports_a_failed_commit_and_leaves_live_for_the_reap(store, capfd):
    r, _ = await _live_run(store)
    await store.run(nuspace.atomic(Space.runs[r].cell.erase()))
    await store.run(close())
    assert "nuspace close: could not end what was live" in capfd.readouterr().err
    # One commit: nothing of it landed.
    assert not (await store.read(Space.runs[r].ended_at.exists()))
    assert not (await store.read(Space.execs[r].cells["c1"].ended_at.exists()))
    assert await store.read(nu.list(_live.keys())) == [r]


async def test_a_kernel_gone_without_a_close_leaves_its_runs_to_the_next_reap(tmp_path):
    """The host's close skipped: the reopen reaps what was live, lost."""
    data = str(tmp_path / "space")
    k = await opened("nuspace-cancelled", data=data, spares=0)
    p, (c,) = await k.plane(FOREVER, backend="mp")
    r = await k.start(p)
    await live_cell(k, r, c)
    await k.close()
    k = await opened("nuspace-cancelled", data=data, spares=0)
    try:
        row = await k.row(r)
        assert (row["exit"], row["error"]) == (EXIT_LOST, LEFT_OVER)
        assert only_cell(row)["exit"] in (EXIT_LOST, EXIT_INTERRUPTED)
    finally:
        await k.close()


async def test_an_ask_never_started_runs_at_the_next_start(tmp_path):
    """A run asked for while no kernel runs stays pending, and the next kernel starts it."""
    data = str(tmp_path / "space")
    k = await opened("nuspace-asked", data=data, spares=0)
    try:
        p, _ = await k.plane(SET_42)
    finally:
        await k.close()
    k = await opened("nuspace-asked", data=data, spares=0)
    try:
        r = await k.start(p, by="nav")
        row = await k.run_row(r, ended, SLOW)
        assert (row["exit"], only_cell(row)["exit"], row["by"]) == (EXIT_OK, EXIT_OK, "nav")
    finally:
        await k.close()


async def test_the_driver_seeds_and_runs_init_only_and_closes_its_run(tmp_path, capfd):
    """The whole life: stamp, ``/.init`` seeded and run by the host; its close ends it, CLOSED."""
    data = str(tmp_path / "space")
    before = time.time()
    k = await opened("nuspace-driver", data=data, driver=True)
    try:
        stamped = Space.info.opened_at.fallback(0.0)
        await k.until(lambda: k.read(stamped), lambda at: at >= before)
        named = system.plane_named(system.init.NAME)
        init_plane = await k.until(lambda: k.read(named), bool)
        # Root holds /.init and nothing else the kernel made.
        assert await k.read(nuspace.plane.children(ROOT)) == [init_plane]
        runs = Space.run_indexes.live_by_node[init_plane].ids
        listed = nu.If(runs.exists(), nu.list(runs.keys()), nu.Literal([]))
        (first,) = await k.until(lambda: k.read(listed), lambda ids: len(ids) == 1)
        (main,) = await k.read(nuspace.plane.children(init_plane))
        assert await k.read(nuspace.cell.title(main)) == system.init.MAIN
        row = await k.run_row(first, lambda x: live(cell_of(x, main)), SLOW)
        assert row["by"] == system.BY
        assert await k.read(nu.list(_live.keys())) == [first]
    finally:
        await k.close()
    capfd.readouterr()
    k = await opened("nuspace-driver", data=data)
    try:
        assert "nuspace reap" not in capfd.readouterr().err
        row = await k.row(first)
        assert (row["exit"], row["error"]) == (EXIT_INTERRUPTED, CLOSED)
    finally:
        await k.close()


async def test_reap_after_a_host_crash(tmp_path):
    """A host killed with SIGKILL mid run: its carriers die with it, the reopen ends the records lost."""
    data = str(tmp_path / "space")
    marker = tmp_path / "live.json"
    lib = str(Path(__file__).resolve().parents[1] / "_lib")
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([lib, os.environ.get("PYTHONPATH", "")])}
    host = subprocess.Popen(  # noqa: S603 -- our own interpreter and module
        [sys.executable, "-m", "_support.crash_host", data, str(marker)], env=env
    )
    try:
        deadline = time.monotonic() + 60
        while not marker.exists():
            assert host.poll() is None, "the host died before its runs were live"
            assert time.monotonic() < deadline, "the host never got its runs live"
            await asyncio.sleep(0.1)
        await asyncio.sleep(0.2)
        left = json.loads(marker.read_text())
        host.send_signal(signal.SIGKILL)
        host.wait(10)
    finally:
        if host.poll() is None:
            host.kill()
    # The mp pool's parent watch: every carrier goes with its host, nested ones too.
    await _all_gone(left["pids"])

    k = await opened("nuspace-reopened", data=data, spares=0)
    try:
        for r in left["runs"]:
            row = await k.row(r)
            assert (row["exit"], row["error"]) == (EXIT_LOST, LEFT_OVER)
            assert [c["exit"] for c in row["cells"]] == [EXIT_LOST, EXIT_LOST]
        assert (await k.live())["live"] == {}
        # The reopened kernel runs again.
        p, _ = await k.plane(SET_42)
        assert (await k.run_row(await k.start(p), ended, SLOW))["exit"] == EXIT_OK
    finally:
        await k.close()
