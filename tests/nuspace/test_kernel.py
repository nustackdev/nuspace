"""The dispatcher with real carriers, headless: Runs start, end, restart in place, get interrupted, killed, reaped.

One kernel for the module, on a throwaway space, with two spares: every
test makes its own plane, with a test copy of a core prog (``async``: every
cell a task in the run's process; ``mp``: every cell in a process of its
own), writes what it wants through ops, and polls the store until the
dispatcher and the prog have made it true. Reap and close are tested on a
bare store, and reap after a real crash of a host process.

Every cell a plane's prog runs is a child Run of the plane's Run. Planes
run a test prog over the kernel contract (every child once,
``_support.once``): what needs the real composition (a prog edit reloading
one cell, restart and stop of one cell, a cell added, removed or moved mid
run, a parent's env override, a crash isolated to one cell, interrupt and
kill two processes down) is nuverse's ``tests/nuverse/test_core.py``. The backend contract, placement and misbehaving-backend tests
went with ``kernel/backends`` (placement is the prog's, through pools);
the env tests became the selector tests: transforms by class in ``load``,
the run's env inherited by every child, the ``.web`` selector headless.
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
import time
from pathlib import Path

import pytest
import pytest_asyncio
from _support import fixed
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
from _support.kernel_selectors import Boom, Mark, Tagged, Trail
from _support.made import MADE

import nu
import nuspace
import nustd.kv
from nu.lang import is_null
from nuspace.kernel import CLOSED, LEFT_OVER, close, init, reap
from nuspace.kernel.records import end_run
from nuspace.selector import ordered
from nuspace.shapes import (
    EXIT_FAILED,
    EXIT_INTERRUPTED,
    EXIT_KILLED,
    EXIT_LOST,
    EXIT_OK,
    EXIT_REVOKED,
    ROOT,
    STATE_PENDING,
    Space,
    State,
)
from nuspace.utils.tree import chain_of, path_of
from nuspace.web.tab.selectors import NO_ADDRESS, selectors


module_loop = pytest.mark.asyncio(loop_scope="module")

#: The reap module itself: the package's ``reap`` name is the function.
reap_module = importlib.import_module("nuspace.kernel.reap")

#: A deadline for waits a loaded machine stretches. Met early, it costs nothing.
SLOW = 20.0

_live = Space.run_indexes.live

#: The module kernel's selectors: the web device's and a test device's first, the assembly's on top.
SELECTORS = ordered(
    [selectors(), {".tagged": Tagged(), ".marked": (Mark("d"),)}],
    {".late": (Mark("L"),), ".marked": (Mark("M"),), ".boom": (Boom(),)},
)


def tick(cell: str) -> nu.Nu:
    return nuspace.Cell.from_id(cell).state(Tick)


@pytest_asyncio.fixture(loop_scope="module", scope="module")
async def space():
    k = await opened(spares=2, selectors=SELECTORS)
    yield k
    await k.close()


async def live_cell(space, r: str, cell: str) -> dict:
    """The run row once the cell's child Run is live."""
    return await space.run_row(r, lambda x: live(cell_of(x, cell)), SLOW)


async def all_live(space, r: str, *cells: str) -> dict:
    return await space.run_row(r, lambda x: all(live(cell_of(x, c)) for c in cells), SLOW)


async def gone_from_live(space, r: str) -> None:
    held = await space.live()
    assert r not in held["live"]
    assert all(r not in v.get("ids", {}) for v in held["live_by_node"].values())
    assert await space.read(nu.Not(Space.runs[r].live_children)) is True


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


@pytest.mark.parametrize("kind", ["async", "mp"])
@module_loop
async def test_a_plane_runs_and_ends_when_its_cells_are_done(space, kind):
    p, (a, b) = await space.plane(SET_42, SET_42, core=kind)
    r = await space.start(p, by="test")
    row = await space.run_row(r, ended, SLOW)
    assert (row["exit"], row["error"], row["by"]) == (EXIT_OK, "", "test")
    assert [c["key"] for c in row["cells"]] == sorted([a, b])
    assert all(c["exit"] == EXIT_OK for c in row["cells"])
    assert all(c["started_at"] <= c["ended_at"] for c in row["cells"])
    assert all((c["parent_run"], c["root"], c["parent"]) == (r, r, p) for c in row["cells"])
    assert row["started_at"] <= row["ended_at"]
    assert (row["parent"], row["node"]) == (ROOT, p)
    assert row["attempts"] == [[row["attempt"], row["started_at"], row["ended_at"], EXIT_OK]]
    for cell in (a, b):
        assert await space.read(tick(cell).n) == 42
    await gone_from_live(space, r)
    # The carrier the dispatcher hosted it on is on the record, a pool handle.
    assert (row["carrier"]["kind"], row["carrier"]["pid"] > 0) == ("mp", True)
    # A child placed in its own process records its carrier; one in process has none.
    held = [c.get("carrier", {}).get("pid", 0) > 0 for c in row["cells"]]
    assert held == [kind == "mp"] * 2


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
async def test_a_failing_cell_records_why_in_its_parents_failed_set(space):
    """A Run's exit is its own prog's: the plane's ended ok, the cell failed is in its failed set."""
    p, (c,) = await space.plane(RAISES)
    r = await space.start(p)
    row = await space.run_row(r, ended, SLOW)
    x = only_cell(row)
    assert (row["exit"], x["exit"]) == (EXIT_OK, EXIT_FAILED)
    assert row["failed_children"] == {c: True}
    assert "boom" in x["error"]
    assert any("boom" in t for t in texts(x, "stderr"))


#: Cell sources that do not build, as people write them: each fails its own Run, never its siblings.
_BROKEN = {
    "syntax": "def out(:\n    pass\n",
    "import": "import no_such_module_anywhere\n\ndef out():\n    return None\n",
    "no_out": "x = 1\n",
    "not_a_term": "def out():\n    return 42\n",
    "exits": "import sys\n\ndef out():\n    sys.exit(3)\n",
    "interrupts": "def out():\n    raise KeyboardInterrupt\n",
}

#: Cells that build, then take their way out while they run.
_QUITS = {
    "exits": "import sys\nimport nu\n\ndef out():\n    return nu.Delay(0.2) >> nu.host(lambda: sys.exit(3), name='Exit')()\n",
    "interrupts": "import nu\n\ndef _stop():\n    raise KeyboardInterrupt\n\ndef out():\n    return nu.Delay(0.2) >> nu.host(_stop, name='Stop')()\n",
}


@pytest.mark.parametrize("kind", ["async", "mp"])
@pytest.mark.parametrize("broken", sorted(_BROKEN))
@module_loop
async def test_a_cell_that_does_not_build_fails_alone_and_the_run_ends(space, kind, broken):
    p, (bad, good) = await space.plane(_BROKEN[broken], SET_42, core=kind)
    r = await space.start(p)
    row = await space.run_row(r, ended, SLOW)
    assert (row["exit"], row["failed_children"]) == (EXIT_OK, {bad: True})
    assert cell_of(row, bad)["exit"] == EXIT_FAILED
    assert cell_of(row, bad)["error"]
    assert cell_of(row, good)["exit"] == EXIT_OK
    assert await space.read(tick(good).n) == 42
    await gone_from_live(space, r)


@pytest.mark.parametrize("kind", ["async", "mp"])
@pytest.mark.parametrize("quits", sorted(_QUITS))
@module_loop
async def test_a_cell_quitting_while_it_runs_ends_and_the_run_ends(space, kind, quits):
    """sys.exit or a KeyboardInterrupt raised in a cell: its Run ends, the plane's ends, nothing is left live."""
    p, (bad, _good) = await space.plane(_QUITS[quits], SET_42, core=kind)
    r = await space.start(p)
    row = await space.run_row(r, ended, SLOW)
    assert cell_of(row, bad)["exit"] != EXIT_OK
    await gone_from_live(space, r)


@module_loop
async def test_a_failing_plane_prog_fails_the_run(space):
    p, _ = await space.plane(SET_42, prog=RAISES)
    r = await space.start(p)
    row = await space.run_row(r, ended, SLOW)
    assert (row["exit"], row["cells"]) == (EXIT_FAILED, [])
    assert "boom" in row["error"]
    assert any("boom" in t for t in texts(row, "stderr"))


@pytest.mark.parametrize("kind", ["async", "mp"])
@module_loop
async def test_output_lands_on_the_cells_own_run(space, kind):
    p, (c,) = await space.plane(FOREVER, core=kind)
    r = await space.start(p)
    row = await space.run_row(r, lambda x: "tick" in texts(cell_of(x, c)), SLOW)
    assert texts(cell_of(row, c), "stdout")[:2] == ["built", "tick"]
    await space.do(nuspace.run.kill(r))
    await space.run_row(r, ended, SLOW)


@pytest.mark.parametrize("kind", ["async", "mp"])
@module_loop
async def test_one_failing_cell_does_not_stop_its_siblings(space, kind):
    p, (steady, bad, ok) = await space.plane(FOREVER, RAISES, SET_42, core=kind)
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
    assert (row["exit"], row["failed_children"]) == (EXIT_INTERRUPTED, {bad: True})


# --- Child Runs: interrupt --------------------------------------------------------------------


@module_loop
async def test_a_child_interrupt_ends_the_child_and_then_the_run(space):
    p, (c,) = await space.plane(FOREVER)
    r = await space.start(p)
    row = await live_cell(space, r, c)
    await space.do(nuspace.run.interrupt(cell_of(row, c)["id"]))
    row = await space.run_row(r, ended, SLOW)
    assert (only_cell(row)["exit"], only_cell(row)["error"]) == (EXIT_INTERRUPTED, "")
    # Nobody interrupted the run: it ran out of live cells.
    assert row["exit"] == EXIT_OK


@pytest.mark.parametrize("how", ["interrupt", "stop", "remove"])
@module_loop
async def test_a_failed_cell_stays_in_the_failed_set_when_the_run_is_interrupted(space, how):
    """No exit precedence: the Run ends interrupted, a policy reads its failed set for the failure."""
    p, (keep, c) = await space.plane(FOREVER, RAISES)
    r = await space.start(p)
    await space.run_row(r, lambda x: cell_of(x, c).get("exit") == EXIT_FAILED, SLOW)
    await live_cell(space, r, keep)
    asked = {
        "interrupt": nuspace.run.interrupt(r),
        "stop": nuspace.run.stop(r),
        "remove": nuspace.cell.remove(nuspace.Cell.from_id(p)),
    }[how]
    await space.do(asked)
    row = await space.run_row(r, ended, SLOW)
    assert (cell_of(row, keep)["exit"], cell_of(row, c)["exit"]) == (EXIT_INTERRUPTED, EXIT_FAILED)
    assert (row["exit"], row["failed_children"]) == (EXIT_INTERRUPTED, {c: True})
    await gone_from_live(space, r)


@module_loop
async def test_a_run_started_before_its_arm_is_hosted(space):
    """Started before any arm hosts it: the dispatcher hosts it."""
    p, (c,) = await space.plane(FOREVER)
    # One commit: the run lands in the live set started already.
    await space.do(
        nuspace.run.add(nuspace.Cell.from_id(p), into=MADE) >> nuspace.run.start(nu.Str(MADE))
    )
    r = await space.run(MADE)
    await live_cell(space, r, c)
    assert (await space.row(r)).get("carrier")
    await space.do(nuspace.run.interrupt(r))
    row = await space.run_row(r, ended, SLOW)
    assert row["exit"] == EXIT_INTERRUPTED


@module_loop
async def test_a_run_whose_arm_restarts_is_hosted_again(space):
    """A notice for a live run restarts its arm: the run is hosted again, never failed."""
    p, (c,) = await space.plane(FOREVER)
    r = await space.start(p)
    await live_cell(space, r, c)
    held = (await space.row(r))["carrier"]
    # Two notices for a run still live: out of the set, then back in.
    await space.do(_live.del_item(r))
    await space.do(_live.set_item(r, True))
    again = await space.run_row(r, lambda x: ended(x) or x.get("carrier") not in (None, held), SLOW)
    assert not ended(again)
    await live_cell(space, r, c)
    await space.do(nuspace.run.interrupt(r))
    row = await space.run_row(r, ended, SLOW)
    assert row["exit"] == EXIT_INTERRUPTED


@module_loop
async def test_run_interrupt_ends_every_child(space):
    p, (a, b) = await space.plane(FOREVER, FOREVER)
    r = await space.start(p)
    await all_live(space, r, a, b)
    await space.do(nuspace.run.interrupt(r))
    row = await space.run_row(r, ended, SLOW)
    assert [c["exit"] for c in row["cells"]] == [EXIT_INTERRUPTED, EXIT_INTERRUPTED]
    assert row["exit"] == EXIT_INTERRUPTED


# --- Restart in place ------------------------------------------------------------------


@pytest.mark.parametrize("kind", ["async", "mp"])
@module_loop
async def test_a_restart_begins_a_new_attempt_on_the_same_run(space, kind):
    """No record is made: the same Run and child Runs, each on a new attempt, the old ones in the rings."""
    p, (c,) = await space.plane(FOREVER, core=kind)
    r = await space.start(p)
    row = await live_cell(space, r, c)
    first, kid = row["attempt"], cell_of(row, c)
    await space.do(nuspace.run.restart(r))
    row = await space.run_row(
        r, lambda x: x["attempt"] != first and live(x) and live(cell_of(x, c)), SLOW
    )
    assert row["ran"] == row["token"]
    assert [(a[0], a[3]) for a in row["attempts"]] == [(first, EXIT_INTERRUPTED)]
    assert cell_of(row, c)["id"] == kid["id"]
    assert cell_of(row, c)["attempt"] != kid["attempt"]
    # Never out of live, nothing new in history.
    assert await space.read(_live.contains(r)) is True
    assert await space.read(nu.list(Space.run_indexes.history[p].ids.keys())) == [r]
    await space.do(nuspace.run.kill(r))
    await space.run_row(r, ended, SLOW)


@module_loop
async def test_an_ended_run_restarted_is_hosted_again(space):
    p, (c,) = await space.plane(SET_42)
    r = await space.start(p)
    first = await space.run_row(r, ended, SLOW)
    await space.do(tick(c).n.set(0))
    await space.do(nuspace.run.restart(r))
    row = await space.run_row(r, lambda x: ended(x) and len(x["attempts"]) == 2, SLOW)
    assert row["exit"] == EXIT_OK
    assert row["attempts"][0][0] == first["attempt"]
    assert row["carrier"]["pid"] != first["carrier"]["pid"]
    assert await space.read(tick(c).n) == 42
    await gone_from_live(space, r)


@module_loop
async def test_a_child_restarted_before_it_started_runs_on_that_run(space):
    """The op makes the child Run before the plane starts: the plane's prog finds it and begins it."""
    p, (c,) = await space.plane(SET_42)
    asked = (
        nuspace.run.add(nuspace.Cell.from_id(p), into=MADE)
        >> nuspace.run.ensure_child(nu.Str(MADE), c, into=MADE)
        >> nuspace.run.restart(nu.Str(MADE))
    )
    kid = await space.made(asked)
    r = await space.read(Space.runs[kid].parent_run)
    row = await space.run_row(r, ended, SLOW)
    x = only_cell(row)
    assert (x["id"], x["exit"], x["ran"]) == (kid, EXIT_OK, x["token"])
    assert x["token"].startswith("t_")
    assert await space.read(tick(c).n) == 42


@module_loop
async def test_a_child_stopped_before_it_started_never_begins(space):
    p, (stopped, runs) = await space.plane(SET_42, SET_42)
    asked = (
        nuspace.run.add(nuspace.Cell.from_id(p), into=MADE)
        >> nuspace.run.ensure_child(nu.Str(MADE), stopped, into=MADE)
        >> nuspace.run.stop(nu.Str(MADE))
    )
    kid = await space.made(asked)
    r = await space.read(Space.runs[kid].parent_run)
    row = await space.run_row(r, ended, SLOW)
    assert (row["exit"], cell_of(row, runs)["exit"]) == (EXIT_OK, EXIT_OK)
    assert (cell_of(row, stopped)["exit"], cell_of(row, stopped)["attempts"]) == (
        EXIT_REVOKED,
        [],
    )
    assert await space.read(tick(stopped).n.fallback(0)) == 0


@module_loop
async def test_a_removed_plane_gets_its_run_stopped(space):
    p, (a, b) = await space.plane(FOREVER, FOREVER)
    r = await space.start(p)
    await all_live(space, r, a, b)
    await space.do(nuspace.cell.remove(nuspace.Cell.from_id(p)))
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
    await space.do(nuspace.cell.remove(nuspace.Cell.from_id(outer)))
    row = await space.run_row(r, ended, SLOW)
    assert (row["exit"], "kill_at" in row) == (EXIT_INTERRUPTED, True)


@module_loop
async def test_a_removal_off_the_runs_chain_leaves_it_alone(space):
    p, (a,) = await space.plane(FOREVER)
    other, _ = await space.plane(FOREVER)
    r = await space.start(p)
    await live_cell(space, r, a)
    await space.do(nuspace.cell.remove(nuspace.Cell.from_id(other)))
    await asyncio.sleep(0.5)
    row = await space.row(r)
    assert (ended(row), "kill_at" in row) == (False, False)
    await space.do(nuspace.run.kill(r))
    await space.run_row(r, ended, SLOW)


@module_loop
async def test_a_run_moved_under_a_plane_then_removed_with_it_gets_stopped(space):
    """The removal watch follows the chain the run moved to."""
    p, (a,) = await space.plane(FOREVER)
    target, _ = await space.plane()
    r = await space.start(p)
    await live_cell(space, r, a)
    await space.do(nuspace.cell.transfer(nuspace.Cell.from_id(p), target))
    await space.run_row(r, lambda x: x["parent"] == target, SLOW)
    await space.do(nuspace.cell.remove(nuspace.Cell.from_id(target)))
    row = await space.run_row(r, ended, SLOW)
    assert (row["exit"], "kill_at" in row) == (EXIT_INTERRUPTED, True)


# --- Selectors and env -----------------------------------------------------------------


def trail(cell: str) -> nu.Nu:
    return nuspace.Cell.from_id(cell).state(Trail).s.fallback("")


async def classed(space, plane: str, prog: str, *classes: str) -> str:
    """A cell of ``plane`` with ``classes``: its id."""
    return await space.made(nuspace.cell.add(plane, prog, classes=list(classes), id_into=MADE))


@module_loop
async def test_selectors_match_a_cells_classes_only(space):
    p, (bare,) = await space.plane(SET_42)
    marked = await classed(space, p, SET_42, "marked")
    r = await space.start(p)
    assert (await space.run_row(r, ended, SLOW))["exit"] == EXIT_OK
    assert await space.read(trail(marked)) == "Md"
    assert await space.read(trail(bare)) == ""


@module_loop
async def test_device_selectors_go_innermost_then_the_assemblys_in_declared_order(space):
    """``.marked`` (device d), ``.late`` (assembly L), ``.marked`` (assembly M): M(L(d(prog)))."""
    p, _ = await space.plane()
    c = await classed(space, p, SET_42, "late", "marked")
    r = await space.start(p)
    assert (await space.run_row(r, ended, SLOW))["exit"] == EXIT_OK
    # The outermost runs first: M, then L, then d, then the prog.
    assert await space.read(trail(c)) == "MLd"
    assert await space.read(tick(c).n) == 42


@pytest.mark.parametrize("kind", ["async", "mp"])
@module_loop
async def test_the_runs_env_reaches_every_child_wherever_it_runs(space, kind):
    p, _ = await space.plane(core=kind)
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
async def test_a_missing_env_means_no_wrap(space):
    """No ``tag`` in the env: the entry gives no transform, so a read of its frame fails."""
    p, _ = await space.plane()
    ok = await classed(space, p, SET_42, "tagged")
    reads = await classed(space, p, READS_TAG, "tagged")
    r = await space.start(p)
    row = await space.run_row(r, ended, SLOW)
    assert cell_of(row, ok)["exit"] == EXIT_OK
    assert cell_of(row, reads)["exit"] == EXIT_FAILED
    assert await space.read(tick(ok).n) == 42


@module_loop
async def test_a_transform_that_raises_fails_the_cell_only(space):
    p, (keep,) = await space.plane(SET_42)
    c = await classed(space, p, SET_42, "boom")
    r = await space.start(p)
    row = await space.run_row(r, ended, SLOW)
    assert (row["exit"], cell_of(row, keep)["exit"]) == (EXIT_OK, EXIT_OK)
    assert row["failed_children"] == {c: True}
    assert (cell_of(row, c)["exit"], "selector boom" in cell_of(row, c)["error"]) == (
        EXIT_FAILED,
        True,
    )


@module_loop
async def test_a_web_cell_runs_headless_with_no_tab_in_its_env(space):
    """The ``.web`` selector wraps only a run asked from a tab: from init, an agent or a test it runs bare."""
    p, _ = await space.plane()
    c = await classed(space, p, SET_42, "web")
    r = await space.start(p)
    row = await space.run_row(r, ended, SLOW)
    assert (row["exit"], cell_of(row, c)["exit"]) == (EXIT_OK, EXIT_OK)
    assert await space.read(tick(c).n) == 42
    # From a tab, the entry reads where web is off the run's env: none named here, so the cell fails saying so.
    r2 = await space.start(p, env={"web": {"sid": "t1", "slot": "x"}})
    row = await space.run_row(r2, ended, SLOW)
    assert cell_of(row, c)["exit"] == EXIT_FAILED
    assert NO_ADDRESS in cell_of(row, c)["error"]


@module_loop
async def test_a_run_restarts_in_place_when_a_plane_above_moves(space):
    """A transfer above the Run's entry: a new attempt on the same Run under the new chain, paths follow."""
    outer, _ = await space.plane()
    p, (c,) = await space.plane(PATH, parent=outer)
    target, _ = await space.plane()
    r = await space.start(p)
    row = await live_cell(space, r, c)
    first, kid = row["attempt"], cell_of(row, c)
    before = await space.until(lambda: space.read(tick(c).s.fallback("")), bool, SLOW)
    await space.do(nuspace.cell.transfer(nuspace.Cell.from_id(outer), target))
    path = await space.read(path_of(chain_of(c)))
    after = await space.until(lambda: space.read(tick(c).s), lambda s: s == path, SLOW)
    assert after != before
    row = await space.run_row(
        r, lambda x: live(cell_of(x, c)) and cell_of(x, c)["attempt"] != kid["attempt"], SLOW
    )
    # The same Run and the same child Run, each on a new attempt; the old ones in their rings.
    assert (row["attempt"] != first, cell_of(row, c)["id"]) == (True, kid["id"])
    assert [a[0] for a in row["attempts"]] == [first]
    assert await space.read(nu.list(Space.run_indexes.history[p].ids.keys())) == [r]
    await space.do(nuspace.run.kill(r))
    await space.run_row(r, ended, SLOW)


@module_loop
async def test_a_run_of_a_moved_plane_itself_follows_it(space):
    p, (c,) = await space.plane(PATH)
    target, _ = await space.plane()
    r = await space.start(p)
    await live_cell(space, r, c)
    await space.do(nuspace.cell.transfer(nuspace.Cell.from_id(p), target))
    await space.run_row(r, lambda x: x["parent"] == target, SLOW)
    path = await space.read(path_of(chain_of(c)))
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


@pytest.mark.parametrize("kind", ["async", "mp"])
@module_loop
async def test_run_stop_kills_after_the_grace(space, kind):
    p, (c,) = await space.plane(BLOCKS, core=kind)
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


@pytest.mark.parametrize("kind", ["async", "mp"])
@module_loop
async def test_run_kill_tears_the_run_down(space, kind):
    p, (a, b) = await space.plane(PID, PID, core=kind)
    r = await space.start(p)
    row = await all_live(space, r, a, b)
    pids = [row["carrier"]["pid"], await pid_of(space, a), await pid_of(space, b)]
    await space.do(nuspace.run.kill(r))
    row = await space.run_row(r, ended, SLOW)
    assert row["exit"] == EXIT_KILLED
    assert [c["exit"] for c in row["cells"]] == [EXIT_KILLED, EXIT_KILLED]
    await gone_from_live(space, r)
    await _all_gone(pids)


# --- Crashes -------------------------------------------------------------------------


@module_loop
async def test_async_a_crash_ends_every_child(space):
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

shared = nuspace.Cell.from_entry(nuspace.Here.cell).parent().state(Shared)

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
    p, (listens, pings) = await space.plane(LISTENS, PINGS, core="mp")
    r = await space.start(p)
    row = await space.run_row(r, lambda x: ended(cell_of(x, listens)), SLOW)
    heard = cell_of(row, listens)
    assert (heard["exit"], heard["error"]) == (EXIT_OK, "")
    shared = nuspace.Cell.from_id(p).state(Shared)
    pong = await space.read(shared.pong)
    assert pong >= 1
    assert await space.read(shared.ping) >= pong
    await space.do(nuspace.run.stop(r))
    row = await space.run_row(r, ended, SLOW)
    assert cell_of(row, pings)["exit"] == EXIT_INTERRUPTED


@module_loop
async def test_closing_leaves_no_processes(space):
    k = await opened("nuspace-closing", spares=1)
    p, (c,) = await k.plane(PID, core="mp")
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
            fixed.plane(ROOT, ASYNC, id="p", name="p")
            >> fixed.cell("p", SET_42, id="c1", name="c1", fabrics=[])
            >> fixed.cell("p", SET_42, id="c2", name="c2", fabrics=[])
        )
    )


async def _started(store, r: str, **carrier: object) -> str:
    """A top-level Run started as a kernel starts it: its carrier, then an attempt begun."""
    placed = nuspace.run.start(r, carrier=carrier) if carrier else nuspace.run.start(r)
    began = nuspace.run.begin(r, version=1, ran="", into=MADE)
    return await store.made(nuspace.atomic(placed >> began))


async def _begun(store, r: str, cell: str) -> str:
    """The child Run of ``cell`` under ``r``, an attempt begun: its id."""
    kid = await store.made(nuspace.atomic(nuspace.run.ensure_child(r, cell, into=MADE)))
    await store.made(nuspace.atomic(nuspace.run.begin(kid, version=1, ran="", into=MADE)))
    return kid


async def test_reap_ends_what_was_started_lost_and_keeps_the_asks(store, capfd):
    """A crash simulated in the store: records left live, as a kernel that died leaves them."""
    await _plane(store)
    r_live = await store.made(nuspace.atomic(nuspace.run.add(nuspace.Cell.from_id("p"), into=MADE)))
    await _started(store, r_live, kind="mp", pid=1)
    r_done = await store.made(nuspace.atomic(nuspace.run.add(nuspace.Cell.from_id("p"), into=MADE)))
    done = await _started(store, r_done)
    await store.run(nuspace.atomic(nuspace.run.end(r_done, done, EXIT_OK)))
    asked = await store.made(
        nuspace.atomic(nuspace.run.add(nuspace.Cell.from_id("p"), by="nav", into=MADE))
    )
    kids = [await _begun(store, r_live, c) for c in ("c1", "c2")]

    await store.run(reap())

    err = capfd.readouterr().err
    assert f"nuspace reap: run {r_live} of cell p was left live" in err
    assert asked not in err
    rec = await store.read(Space.runs[r_live].extract())
    assert (rec["exit"], rec["error"]) == (EXIT_LOST, LEFT_OVER)
    for kid in kids:
        x = await store.read(Space.runs[kid].extract())
        assert (x["exit"], x["error"]) == (EXIT_LOST, LEFT_OVER)
    assert (await store.read(Space.runs[r_done].exit)) == EXIT_OK
    # The ask was never started: it stays live and pending, nothing else does.
    rec = await store.read(Space.runs[asked].extract())
    assert rec["state"] == STATE_PENDING and "started_at" not in rec
    assert await store.read(_live.extract()) == {asked: True}
    assert await store.read(Space.run_indexes.live_by_node["p"].ids.extract()) == {asked: True}
    # Live is usable again: a new run lands in it.
    r = await store.made(nuspace.atomic(nuspace.run.add(nuspace.Cell.from_id("p"), into=MADE)))
    assert sorted(await store.read(nu.list(_live.keys()))) == sorted([asked, r])


async def test_reap_names_a_few_leftovers_and_counts_the_rest(store, capfd):
    """A crash of a busy space: the first few named, one line for the rest, every one ended."""
    await _plane(store)
    many = reap_module.SHOWN + 3
    runs = []
    for _ in range(many):
        r = await store.made(nuspace.atomic(nuspace.run.add(nuspace.Cell.from_id("p"), into=MADE)))
        await _started(store, r, kind="mp", pid=1)
        runs.append(r)

    await store.run(reap())

    err = capfd.readouterr().err
    assert err.count("was left live, ending it lost") == reap_module.SHOWN
    assert "nuspace reap: and 3 more left live, ending them lost too" in err
    for r in runs:
        assert (await store.read(Space.runs[r].exit)) == EXIT_LOST


async def test_end_run_ends_every_live_run_below_it_and_only_those(store):
    """Grandchildren too, by the live sets; a child ended already keeps its end."""
    await _plane(store)
    await store.run(nuspace.atomic(fixed.plane("p", ASYNC, id="q", name="q")))
    r = await store.made(nuspace.atomic(nuspace.run.add(nuspace.Cell.from_id("p"), into=MADE)))
    await _started(store, r)
    c1, q = await _begun(store, r, "c1"), await _begun(store, r, "q")
    g = await _begun(store, q, "c2")
    done = await _begun(store, r, "c2")
    await _end_child(store, done, EXIT_OK)
    await store.run(nuspace.atomic(end_run(r, EXIT_KILLED)))
    for run in (r, c1, q, g):
        rec = await store.read(Space.runs[run].extract())
        assert (rec["exit"], rec["state"], rec["live_children"]) == (EXIT_KILLED, "ended", {})
    assert await store.read(Space.runs[done].exit) == EXIT_OK
    # Guarded: again is nothing.
    await store.run(nuspace.atomic(end_run(r, EXIT_FAILED)))
    assert await store.read(Space.runs[r].exit) == EXIT_KILLED


async def test_reap_on_a_clean_store_writes_nothing_and_says_nothing(store, capfd):
    await store.run(reap())
    assert capfd.readouterr().err == ""
    assert await store.read(nu.Not(_live)) is True


async def test_reap_clears_live_even_when_the_ends_fail(store, capfd):
    """An index naming a run whose row a half written op left inconsistent: live is cleared anyway."""
    await _plane(store)
    r = await store.made(nuspace.atomic(nuspace.run.add(nuspace.Cell.from_id("p"), into=MADE)))
    await _started(store, r)
    # The row lost its node: run.end's index delete raises.
    await store.run(nuspace.atomic(Space.runs[r].node.erase()))
    await store.run(reap())
    assert "could not end the leftovers" in capfd.readouterr().err
    assert await store.read(nu.Not(_live)) is True


async def test_reap_ends_the_leftovers_even_when_the_warnings_fail(store, capfd, monkeypatch):
    await _plane(store)
    r = await store.made(nuspace.atomic(nuspace.run.add(nuspace.Cell.from_id("p"), into=MADE)))
    await _started(store, r)
    monkeypatch.setattr(reap_module, "_warnings", lambda: nu.Raise("list boom"))
    await store.run(reap())
    assert "nuspace reap: could not list the leftovers: " in capfd.readouterr().err
    assert await store.read(Space.runs[r].exit) == EXIT_LOST
    assert await store.read(nu.Not(_live)) is True


# --- Close ------------------------------------------------------------------------------


async def _live_run(store) -> tuple[str, list[str]]:
    """A started Run left live in the store, as a closing kernel finds it: two child Runs begun."""
    await _plane(store)
    r = await store.made(nuspace.atomic(nuspace.run.add(nuspace.Cell.from_id("p"), into=MADE)))
    await _started(store, r)
    return r, [await _begun(store, r, c) for c in ("c1", "c2")]


async def _end_child(store, kid: str, exit: str, error: str = "") -> None:
    attempt = await store.read(Space.runs[kid].attempt)
    await store.run(nuspace.atomic(nuspace.run.end(kid, attempt, exit, error)))


async def test_close_ends_what_is_live_interrupted_and_skips_what_ended(store, capfd):
    r, kids = await _live_run(store)
    await _end_child(store, kids[1], EXIT_OK)

    await store.run(close())

    assert capfd.readouterr().err == ""
    rec = await store.read(Space.runs[r].extract())
    assert (rec["exit"], rec["error"]) == (EXIT_INTERRUPTED, CLOSED)
    x = await store.read(Space.runs[kids[0]].extract())
    assert (x["exit"], x["error"]) == (EXIT_INTERRUPTED, CLOSED)
    assert await store.read(Space.runs[kids[1]].exit) == EXIT_OK
    assert await store.read(nu.Not(_live)) is True


async def test_close_leaves_an_ask_pending(store):
    r, _ = await _live_run(store)
    asked = await store.made(
        nuspace.atomic(nuspace.run.add(nuspace.Cell.from_id("p"), by="nav", into=MADE))
    )
    await store.run(close())
    assert await store.read(Space.runs[r].exit) == EXIT_INTERRUPTED
    rec = await store.read(Space.runs[asked].extract())
    assert rec["state"] == STATE_PENDING and "started_at" not in rec
    assert await store.read(nu.list(_live.keys())) == [asked]


async def test_close_leaves_a_run_mid_restart_pending(store):
    """An attempt ended under a token a restart moved: the Run waits for the next kernel."""
    r, _ = await _live_run(store)
    attempt = await store.read(Space.runs[r].attempt)
    restarted = nuspace.run.restart(r) >> nuspace.run.end(r, attempt, EXIT_INTERRUPTED)
    await store.run(nuspace.atomic(restarted))
    await store.run(close())
    assert await store.read(Space.runs[r].state) == STATE_PENDING
    assert await store.read(nu.list(_live.keys())) == [r]


async def test_close_keeps_a_failed_child_in_the_failed_set(store):
    r, kids = await _live_run(store)
    await _end_child(store, kids[0], EXIT_FAILED, "boom")
    await store.run(close())
    assert (await store.read(Space.runs[r].exit)) == EXIT_INTERRUPTED
    assert (await store.read(Space.runs[r].failed_children.extract())) == {"c1": True}
    assert (await store.read(Space.runs[kids[1]].exit)) == EXIT_INTERRUPTED


async def test_close_reports_a_failed_commit_and_leaves_live_for_the_reap(store, capfd):
    r, kids = await _live_run(store)
    await store.run(nuspace.atomic(Space.runs[r].node.erase()))
    await store.run(close())
    assert "nuspace close: could not end what was live" in capfd.readouterr().err
    # One commit: nothing of it landed.
    assert not (await store.read(Space.runs[r].ended_at.exists()))
    assert not (await store.read(Space.runs[kids[0]].ended_at.exists()))
    assert await store.read(nu.list(_live.keys())) == [r]


async def test_a_kernel_gone_without_a_close_leaves_its_runs_to_the_next_reap(tmp_path):
    """The host's close skipped: the reopen reaps what was live, lost."""
    data = str(tmp_path / "space")
    k = await opened("nuspace-cancelled", data=data, spares=0)
    p, (c,) = await k.plane(FOREVER, core="mp")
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
        named = init.plane_named(init.NAME)
        init_plane = await k.until(lambda: k.read(named), bool)
        # Root holds /.init and nothing else the kernel made.
        assert await k.read(nuspace.plane.children(ROOT)) == [init_plane]
        runs = Space.run_indexes.live_by_node[init_plane].ids
        listed = nu.If(runs.exists(), nu.list(runs.keys()), nu.Literal([]))
        (first,) = await k.until(lambda: k.read(listed), lambda ids: len(ids) == 1)
        (main,) = await k.read(nuspace.plane.children(init_plane))
        assert await k.read(nuspace.cell.title(nuspace.Cell.from_id(main))) == init.MAIN
        row = await k.run_row(first, lambda x: live(cell_of(x, main)), SLOW)
        assert row["by"] == init.START_BY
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
