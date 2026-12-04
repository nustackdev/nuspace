"""The system planes against a bare store: made at open, their ops, what they raise.

No kernel: what the ops write is read back. The drivers run in
``test_system_planes``.
"""

from __future__ import annotations

import pytest
from _support.made import MADE

import nu
import nuspace
from nu.prog import ConstructionError
from nuspace import system
from nuspace.errors import Exists, Missing, Refused, Removed
from nuspace.shapes import ROOT, Space, State
from nuspace.system import init, reactions, supervisor
from nuspace.utils.tree import parent_of, stamped


STORES = ("memory", "sqlite")

PROG = "def out():\n    return nu.Noop()\n"


async def made_plane(store, **kwargs) -> str:
    return await store.made(nuspace.atomic(nuspace.plane.add(ROOT, PROG, into=MADE, **kwargs)))


async def named(store, name: str) -> str:
    """The id of root's child named ``name``."""
    return await store.read(system.plane_named(name))


async def cells_of(store, name: str) -> list[str]:
    """The cell ids of root's child named ``name``, in order."""
    return await store.read(nuspace.plane.children(system.plane_named(name)))


async def installed(store) -> None:
    """``/.init`` seeded, then the supervisor and the reactions installed."""
    await store.run(system.ensure() >> supervisor.install() >> reactions.install())


async def park(store) -> str:
    """The reactions plane's park cell: its first."""
    return (await cells_of(store, reactions.NAME))[0]


async def removed(store, cell: str) -> bool:
    return await store.read(stamped(parent_of(cell), cell))


# --- the set ------------------------------------------------------------------------


async def test_ensure_seeds_init_once_and_nothing_else(store):
    await store.run(system.ensure())
    init_id = await named(store, init.NAME)
    # A minted id, like any plane's: code finds it by path.
    assert init_id.startswith("p_")
    # The kernel seeds nothing else: no supervisor, no reactions, no reload.
    names = Space.indexes.by_name[ROOT].ids
    assert init_id in await store.read(nuspace.plane.children(ROOT))
    for name in (supervisor.NAME, reactions.NAME, "reload", "supervisor", "reactions"):
        assert await store.read(names.contains(name)) is False
    node = await store.read(Space.nodes[init_id].extract())
    assert (node["system"], node["kind"], node["prog"]) == (True, "plane", init.PROG)
    (main,) = await cells_of(store, init.NAME)
    assert main.startswith("c_")
    assert await store.read(nuspace.cell.title(main)) == init.MAIN
    assert await store.read(Space.nodes[main].prog) == init.CELL
    assert await store.read(nuspace.at(init.PATH).id) == init_id
    assert await store.read(nu.list(init.boot_list().keys())) == []
    # Idempotent, and an edited boot list is left as it is.
    p = await made_plane(store)
    await store.run(nuspace.atomic(init.boot(p)))
    await store.run(system.ensure())
    assert await named(store, init.NAME) == init_id
    assert await cells_of(store, init.NAME) == [main]
    assert await store.read(nu.list(init.boot_list().keys())) == [p]


async def test_install_trees_add_their_plane_once_and_boot_it(store):
    await installed(store)
    ids = {name: await named(store, name) for name in (supervisor.NAME, reactions.NAME)}
    assert all(pid.startswith("p_") for pid in ids.values())
    for pid in ids.values():
        node = await store.read(Space.nodes[pid].extract())
        assert (node["system"], node["prog"]) == (True, init.PROG)
    (main,) = await cells_of(store, supervisor.NAME)
    assert await store.read(Space.nodes[main].prog) == supervisor.CELL
    assert await store.read(Space.nodes[await park(store)].prog) == reactions.PARK_PROG
    assert set(await store.read(nu.list(init.boot_list().keys()))) == set(ids.values())
    assert await store.read(supervisor.supervised().extract()) == {}
    assert await store.read(reactions.registry().by_plane.extract()) == {}
    # Safe to run again.
    await installed(store)
    assert {name: await named(store, name) for name in ids} == ids
    assert await cells_of(store, supervisor.NAME) == [main]


async def test_start_asks_for_one_init_run(store):
    await store.run(system.ensure())
    await store.run(system.start())
    await store.run(system.start())
    plane = system.plane_named(init.NAME)
    live = await store.read(Space.run_indexes.live_by_node[plane].ids.extract())
    (run,) = live
    assert await store.read(Space.runs[run].by) == system.BY


async def test_a_system_plane_cannot_be_removed(store):
    await installed(store)
    for name in (init.NAME, supervisor.NAME):
        with pytest.raises(Refused):
            await store.run(nuspace.atomic(nuspace.cell.remove(await named(store, name))))


# --- init -----------------------------------------------------------------------------


async def test_boot_and_unboot(store):
    await installed(store)
    p = await made_plane(store)
    await store.run(nuspace.atomic(init.boot(p)))
    assert await store.read(init.boot_list()[p]) is True
    with pytest.raises(Exists):
        await store.run(nuspace.atomic(init.boot(p)))
    await store.run(nuspace.atomic(init.boot(p, exists_ok=True)))
    await store.run(nuspace.atomic(init.unboot(p)))
    assert await store.read(init.boot_list()[p].exists()) is False
    with pytest.raises(Missing):
        await store.run(nuspace.atomic(init.unboot(p)))
    await store.run(nuspace.atomic(init.unboot(p, missing_ok=True)))


async def test_boot_refuses_a_missing_or_removed_plane(store):
    await installed(store)
    with pytest.raises(Missing):
        await store.run(nuspace.atomic(init.boot("nope")))
    p = await made_plane(store)
    await store.run(nuspace.atomic(nuspace.cell.remove(p)))
    with pytest.raises(Removed):
        await store.run(nuspace.atomic(init.boot(p)))


# --- supervisor -----------------------------------------------------------------------


async def test_supervise_and_unsupervise(store):
    await installed(store)
    p = await made_plane(store)
    row = supervisor.supervised()[p]
    await store.run(nuspace.atomic(supervisor.supervise(p, policy=supervisor.ON_FAILURE)))
    assert await store.read(row.extract()) == {"policy": supervisor.ON_FAILURE}
    with pytest.raises(Exists):
        await store.run(nuspace.atomic(supervisor.supervise(p, policy=supervisor.ALWAYS)))
    await store.run(
        nuspace.atomic(supervisor.supervise(p, policy=supervisor.ALWAYS, delay=2.5, exists_ok=True))
    )
    assert await store.read(row.extract()) == {"policy": supervisor.ALWAYS, "delay": 2.5}
    # Back to the backoff: the delay goes.
    await store.run(
        nuspace.atomic(supervisor.supervise(p, policy=supervisor.ON_FAILURE, exists_ok=True))
    )
    assert await store.read(row.extract()) == {"policy": supervisor.ON_FAILURE}
    await store.run(nuspace.atomic(supervisor.unsupervise(p)))
    assert await store.read(row.exists()) is False
    with pytest.raises(Missing):
        await store.run(nuspace.atomic(supervisor.unsupervise(p)))
    await store.run(nuspace.atomic(supervisor.unsupervise(p, missing_ok=True)))


async def test_supervise_forgets_a_run_that_is_over(store):
    """A plane its policy left down comes up again: supervising it asks for it to run."""
    await installed(store)
    p = await made_plane(store)
    run = await store.made(nuspace.atomic(nuspace.run.add(p, into=MADE)))
    row = supervisor.supervised()[p]
    await store.run(
        nuspace.atomic(supervisor.supervise(p, policy=supervisor.ON_FAILURE) >> row.run.set(run))
    )
    await store.run(
        nuspace.atomic(supervisor.supervise(p, policy=supervisor.ON_FAILURE, exists_ok=True))
    )
    assert await store.read(row.run) == run
    await store.run(nuspace.atomic(nuspace.run.end(run, "ok")))
    await store.run(
        nuspace.atomic(supervisor.supervise(p, policy=supervisor.ON_FAILURE, exists_ok=True))
    )
    assert await store.read(row.run.exists()) is False


async def test_supervise_refuses(store):
    await installed(store)
    with pytest.raises(Missing):
        await store.run(nuspace.atomic(supervisor.supervise("nope", policy=supervisor.ON_FAILURE)))
    p = await made_plane(store)
    with pytest.raises(Refused):
        supervisor.supervise(p, policy="sometimes")
    with pytest.raises(Refused):
        supervisor.supervise(p, policy=supervisor.ON_FAILURE, delay=-1.0)
    with pytest.raises(Refused):
        await store.run(nuspace.atomic(supervisor.supervise(p, policy=nu.Str("sometimes"))))
    await store.run(nuspace.atomic(nuspace.cell.remove(p)))
    with pytest.raises(Removed):
        await store.run(nuspace.atomic(supervisor.supervise(p, policy=supervisor.ON_FAILURE)))


# --- reactions ------------------------------------------------------------------------


CHANGE = 'nuspace.at.id("watched").state(Box).body.on_change()'
IMPORTS = ("from _support.contents import Note as Box",)


async def test_add_writes_a_reaction_cell_and_where_it_is_kept(store):
    await installed(store)
    p = await made_plane(store)
    r = await store.made(reactions.add(CHANGE, p, imports=IMPORTS, into=MADE))
    cell = await store.read(Space.nodes[r].extract())
    assert (await store.read(parent_of(r)), cell["fabrics"]) == (
        await named(store, reactions.NAME),
        [],
    )
    assert await store.read(nuspace.cell.title(r)) == r
    assert f"react(\n        {CHANGE},\n        PLANE,\n        REACTION,\n    )" in cell["prog"]
    assert "nuspace.utils" not in cell["prog"]
    assert f"PLANE = {p!r}" in cell["prog"]
    assert f"REACTION = {r!r}" in cell["prog"]
    assert IMPORTS[0] in cell["prog"]
    assert await cells_of(store, reactions.NAME) == [await park(store), r]
    assert await store.read(State.nodes[r].extract()) == {"plane": p}
    assert await store.read(reactions.registry().by_plane[p].ids.extract()) == {r: True}
    # Additive: the same pair twice is two reactions.
    again = await store.made(reactions.add(CHANGE, p, imports=IMPORTS, into=MADE))
    assert again != r
    assert set(await store.read(reactions.registry().by_plane[p].ids.extract())) == {r, again}


@pytest.mark.parametrize(
    ("change", "imports"),
    [("not python (", ()), (CHANGE, ()), (CHANGE, ("from nowhere import Box",))],
)
async def test_add_refuses_source_that_does_not_load_and_writes_nothing(store, change, imports):
    await installed(store)
    p = await made_plane(store)
    with pytest.raises(ConstructionError):
        await store.run(reactions.add(change, p, imports=imports))
    assert await cells_of(store, reactions.NAME) == [await park(store)]
    assert await store.read(reactions.registry().by_plane[p].exists()) is False


async def test_add_refuses_a_missing_or_removed_plane(store):
    await installed(store)
    with pytest.raises(Missing):
        await store.run(reactions.add(CHANGE, "nope", imports=IMPORTS))
    p = await made_plane(store)
    await store.run(nuspace.atomic(nuspace.cell.remove(p)))
    with pytest.raises(Removed):
        await store.run(reactions.add(CHANGE, p, imports=IMPORTS))
    assert await cells_of(store, reactions.NAME) == [await park(store)]


async def test_remove_takes_the_cell_and_its_entry(store):
    await installed(store)
    p = await made_plane(store)
    r = await store.made(reactions.add(CHANGE, p, imports=IMPORTS, into=MADE))
    await store.run(reactions.remove(r))
    assert await removed(store, r) is True
    assert await store.read(reactions.registry().by_plane[p].ids.extract()) == {}
    with pytest.raises(Missing):
        await store.run(reactions.remove(r))
    with pytest.raises(Missing):
        await store.run(reactions.remove("nope"))
    with pytest.raises(Missing):
        await store.run(reactions.remove(await park(store)))


async def test_clear_removes_every_reaction_of_a_plane(store):
    await installed(store)
    p, other = await made_plane(store), await made_plane(store)
    mine = [await store.made(reactions.add(CHANGE, p, imports=IMPORTS, into=MADE)) for _ in "ab"]
    kept = await store.made(reactions.add(CHANGE, other, imports=IMPORTS, into=MADE))
    # An entry naming no live reaction, as a crash between commits leaves: dropped.
    await store.run(nuspace.atomic(reactions.registry().by_plane[p].ids.set_item("gone", True)))
    await store.run(reactions.clear(p))
    assert all([await removed(store, r) for r in mine])
    assert await store.read(reactions.registry().by_plane[p].ids.extract()) == {}
    assert await removed(store, kept) is False
    # None is fine.
    await store.run(reactions.clear(p))
    await store.run(reactions.clear("never"))
