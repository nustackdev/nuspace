"""The system planes' drivers with real carriers, headless: init.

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
from _support.kernel import ASYNC, SET_42, Kernel, ended, live, opened

import nu
import nuspace
from nuspace.kernel import init
from nuspace.shapes import EXIT_OK, Space, State


module_loop = pytest.mark.asyncio(loop_scope="module")

NAME = "nuspace-system"

#: A deadline for waits a loaded machine stretches. Met early, it costs nothing.
SLOW = 20.0

#: A system plane as an install tree makes one (nuverse's reactions, say): one cell parked forever.
PARKED = ".parked"
PARK_PROG = "import nu\n\n\ndef out():\n    return nu.Park()\n"

#: What a host's assembly runs at init: ``/.init``, then a system plane booted through it.
INSTALLED = init.ensure() >> init.install(PARKED, (("park", PARK_PROG),), prog=ASYNC)


async def open_space(name: str, *, data: str | None = None) -> Kernel:
    """A kernel open the way a host opens one: system planes made, ``opened_at`` stamped, init asked for."""
    k = await opened(name, data=data, spares=2)
    await k.run(INSTALLED)
    await k.do(Space.info.opened_at.set(time.time()))
    await k.run(init.start())
    return k


@pytest_asyncio.fixture(loop_scope="module", scope="module")
async def space():
    k = await opened(NAME, spares=2)
    await k.run(INSTALLED)
    booted, _ = await k.plane(SET_42)
    await k.do(Space.info.opened_at.set(time.time()))
    await k.do(init.boot(booted))
    await k.run(init.start())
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
    return init.plane_named(name)


def first_cell(row: dict) -> dict:
    return row["cells"][0] if row.get("cells") else {}


# --- init ---------------------------------------------------------------------------


@module_loop
async def test_init_runs_its_boot_list_once_per_open(space):
    (own,) = await until_runs(space, of(init.NAME), lambda rs: rs and live(first_cell(rs[0])))
    assert own["by"] == init.START_BY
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
async def test_system_planes_have_slug_ids_and_dot_names(space):
    assert await space.read(of(init.NAME)) == init.INIT_ID
    for name in (init.NAME, PARKED):
        pid = await space.read(of(name))
        assert await space.read(nuspace.cell.title(nuspace.CellRef.of("~", pid))) == name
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
