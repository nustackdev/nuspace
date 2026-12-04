"""The system planes' drivers with real carriers, headless: init; and reloads.

One space for the module, opened the way a host opens one: the kernel up,
``/.init`` seeded, a parked system plane installed, ``opened_at`` stamped, a user plane booted, then
init's run asked for. The supervisor and the reactions are nuverse's: their
drivers' tests live there (``tests/nuverse/test_supervisor.py``, ``test_reactions.py``). init brings up the rest. Every test makes its own
planes and polls the store until the drivers have acted.
"""

from __future__ import annotations

import asyncio
import time

import pytest
import pytest_asyncio
from _support.kernel import SET_42, Kernel, cell_of, ended, live, opened, prog
from _support.made import MADE

import nu
import nuspace
from nu.lang import is_null
from nuspace import system
from nuspace.shapes import EXIT_OK, Space, State
from nuspace.system import init


module_loop = pytest.mark.asyncio(loop_scope="module")

NAME = "nuspace-system"

#: A deadline for waits a loaded machine stretches. Met early, it costs nothing.
SLOW = 20.0

#: A system plane as an install tree makes one (nuverse's reactions, say): one cell parked forever.
PARKED = ".parked"
PARK_PROG = "import nu\n\n\ndef out():\n    return nu.Park()\n"

#: What a host's assembly runs at init: ``/.init``, then a system plane booted through it.
INSTALLED = system.ensure() >> system.install(PARKED, (("park", PARK_PROG),))


def version(v: str) -> str:
    """Writes ``v`` to its state, then runs until stopped."""
    set_v = f'nuspace.atomic(nuspace.at(".").state(Tick).s.set("{v}"))'
    return prog(f"return {set_v} >> nu.ForeverDo(nu.Delay(0.05))")


async def open_space(name: str, *, data: str | None = None) -> Kernel:
    """A kernel open the way a host opens one: system planes made, ``opened_at`` stamped, init asked for."""
    k = await opened(name, data=data, spares=2)
    await k.run(INSTALLED)
    await k.do(Space.info.opened_at.set(time.time()))
    await k.run(system.start())
    return k


@pytest_asyncio.fixture(loop_scope="module", scope="module")
async def space():
    k = await opened(NAME, spares=2)
    await k.run(INSTALLED)
    booted, _ = await k.plane(SET_42)
    await k.do(Space.info.opened_at.set(time.time()))
    await k.do(init.boot(booted))
    await k.run(system.start())
    k.booted = booted
    yield k
    await k.close()


async def runs_of(k: Kernel, plane: str) -> list[dict]:
    """Every run of a plane, oldest first, as :meth:`Kernel.row` reads it. Test only."""
    ids = Space.run_indexes.history[plane].ids
    listed = await k.read(nu.If(ids.exists(), nu.list(ids.keys()), nu.Literal([])))
    return [await k.row(r) for r in listed]


async def until_runs(k: Kernel, plane: str, pred, timeout: float = SLOW) -> list[dict]:
    return await k.until(lambda: runs_of(k, plane), pred, timeout)


def of(name: str) -> nu.Str:
    """The id of the system plane named ``name`` under root, as a term: one index read."""
    return system.plane_named(name)


def first_cell(row: dict) -> dict:
    return row["cells"][0] if row.get("cells") else {}


# --- init ---------------------------------------------------------------------------


@module_loop
async def test_init_runs_its_boot_list_once_per_open(space):
    (own,) = await until_runs(space, of(init.NAME), lambda rs: rs and live(first_cell(rs[0])))
    assert own["by"] == system.BY
    (row,) = await until_runs(space, of(PARKED), lambda rs: rs and live(first_cell(rs[0])))
    assert row["by"] == init.BY
    # The parked plane stays up: its park cell never ends.
    (park,) = await space.read(nuspace.plane.children(of(PARKED)))
    assert [c["node"] for c in row["cells"]] == [park]
    (row,) = await until_runs(space, space.booted, lambda rs: rs and ended(rs[0]))
    assert (row["by"], row["exit"]) == (init.BY, EXIT_OK)
    assert await space.read(State.nodes[first_cell(row)["node"]].extract()) == {"n": 42}
    # Ended in this open, so not run again.
    await asyncio.sleep(0.6)
    assert len(await runs_of(space, space.booted)) == 1


@module_loop
async def test_system_planes_have_minted_ids_and_dot_names(space):
    for name in (init.NAME, PARKED):
        pid = await space.read(of(name))
        assert pid.startswith("p_")
        assert await space.read(nuspace.cell.title(pid)) == name
        assert await space.read(Space.nodes[pid].system) is True


@module_loop
async def test_init_runs_a_plane_booted_mid_open_once(space):
    p, _ = await space.plane(SET_42)
    await space.do(init.boot(p))
    (row,) = await until_runs(space, p, lambda rs: rs and ended(rs[0]))
    assert row["by"] == init.BY
    # Another list change: a plane that ran in this open stays down.
    q, _ = await space.plane(SET_42)
    await space.do(init.boot(q))
    await until_runs(space, q, lambda rs: rs and ended(rs[0]))
    assert len(await runs_of(space, p)) == 1


@module_loop
async def test_a_held_plane_is_left_to_whoever_holds_it(space):
    """init leaves a held plane alone, booted or not: the supervisor's runs are the supervisor's."""
    p, _ = await space.plane(SET_42)
    await space.do(init.hold(p) >> init.boot(p))
    await asyncio.sleep(0.8)
    assert await runs_of(space, p) == []
    # Released: on the boot list, so init runs it once.
    await space.do(init.release(p) >> init.unboot(p))
    await space.do(init.boot(p))
    (row,) = await until_runs(space, p, lambda rs: rs and ended(rs[0]))
    assert row["by"] == init.BY


# --- reloads: the prog's reconcile, keyed by prog version ----------------------------------


@module_loop
async def test_an_edit_reruns_a_rewritten_cell_and_a_new_cell_runs(space):
    """What the reload plane did, now the plane prog's reconcile: same exec, a new attempt."""
    p, (c,) = await space.plane(version("v1"))
    r = await space.made(nuspace.run.add(p, by="test", into=MADE))
    old = first_cell(await space.run_row(r, lambda x: live(first_cell(x)), SLOW))
    await space.do(nuspace.cell.set_prog(c, version("v2"), fabrics=[]))
    row = await space.run_row(
        r, lambda x: first_cell(x).get("version") == 2 and live(first_cell(x)), SLOW
    )
    new = first_cell(row)
    assert (new["key"], new["attempt"] != old["attempt"]) == (old["key"], True)
    state = State.nodes[c].extract()
    await space.until(lambda: space.read(state), lambda s: not is_null(s) and s.get("s") == "v2")
    added = await space.made(nuspace.cell.add(p, SET_42, fabrics=[], into=MADE))
    row = await space.run_row(r, lambda x: ended(cell_of(x, added)), SLOW)
    assert cell_of(row, added)["exit"] == EXIT_OK
    await space.do(nuspace.run.kill(r))
    await space.run_row(r, ended, SLOW)


@module_loop
async def test_an_edit_runs_again_a_cell_whose_attempt_ended(space):
    """A cell that drew and returned, in a run kept live by another, runs again on an edit."""
    p, (keeps, once) = await space.plane(version("v1"), SET_42)
    r = await space.made(nuspace.run.add(p, by="test", into=MADE))
    row = await space.run_row(
        r, lambda x: ended(cell_of(x, once)) and live(cell_of(x, keeps)), SLOW
    )
    kept = cell_of(row, keeps)["attempt"]
    seven = prog("return nuspace.atomic(nuspace.at('.').state(Tick).n.set(7))")
    await space.do(nuspace.cell.set_prog(once, seven, fabrics=[]))
    row = await space.run_row(
        r, lambda x: cell_of(x, once).get("version") == 2 and ended(cell_of(x, once)), SLOW
    )
    assert cell_of(row, once)["exit"] == EXIT_OK
    assert cell_of(row, keeps)["attempt"] == kept
    assert (await space.read(State.nodes[once].extract()))["n"] == 7
    await space.do(nuspace.run.kill(r))
    await space.run_row(r, ended, SLOW)
