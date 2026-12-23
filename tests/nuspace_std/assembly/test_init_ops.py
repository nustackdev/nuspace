"""The system planes against a bare store: made at open, their ops, what they raise.

No kernel: what the ops write is read back. The drivers run in
``test_init_planes``.
"""

from __future__ import annotations

import re

import pytest
from _support.made import MADE

import nu
import nuspace
from nuspace.errors import Exists, Missing, Refused, Removed
from nuspace.kernel import init
from nuspace.shapes import ROOT, Space
from nuspace.utils.tree import parent_of, stamped


STORES = ("memory", "sqlite")

PROG = "def out():\n    return nu.Noop()\n"

#: A system plane as an install tree makes one (nuverse's reactions, say): one cell parked forever.
PARKED = ".parked"
PARK_PROG = "import nu\n\n\ndef out():\n    return nu.Park()\n"


async def made_plane(store, **kwargs) -> str:
    return await store.made(nuspace.atomic(nuspace.plane.add(ROOT, PROG, id_into=MADE, **kwargs)))


async def named(store, name: str) -> str:
    """The id of root's child named ``name``."""
    return await store.read(init.plane_named(name))


async def cells_of(store, name: str) -> list[str]:
    """The cell ids of root's child named ``name``, in order."""
    return await store.read(nuspace.plane.children(init.plane_named(name)))


async def installed(store) -> None:
    """``/.init`` seeded, then a system plane installed through it (nuverse's are installed by autoseed)."""
    await store.run(init.ensure() >> init.install(PARKED, (("park", PARK_PROG),), prog=PROG))


async def park(store) -> str:
    """The parked plane's one cell."""
    return (await cells_of(store, PARKED))[0]


async def removed(store, cell: str) -> bool:
    return await store.read(stamped(parent_of(cell), cell))


# --- the set ------------------------------------------------------------------------


async def test_ensure_seeds_init_once_and_nothing_else(store):
    await store.run(init.ensure())
    init_id = await named(store, init.NAME)
    # The kernel's fixed id; code finds it by path.
    assert init_id == init.INIT_ID
    # The kernel seeds nothing else: no supervisor, no reactions, no reload.
    names = Space.indexes.by_name[ROOT].ids
    assert init_id in await store.read(nuspace.plane.children(ROOT))
    for name in (".supervisor", ".reactions", "reload", "supervisor", "reactions"):
        assert await store.read(names.contains(name)) is False
    node = await store.read(Space.nodes[init_id].extract())
    assert (node["system"], node["kind"], node["prog"]) == (True, "plane", init.PROG)
    (main,) = await cells_of(store, init.NAME)
    assert re.fullmatch(r"[a-z]+-[a-z]+-[1-9A-HJ-NP-Za-km-z]{6}", main)
    assert await store.read(nuspace.cell.title(nuspace.Cell.from_id(main))) == init.MAIN
    assert await store.read(Space.nodes[main].prog) == init.CELL
    assert await store.read(nuspace.Cell.from_path(init.PATH).id) == init_id
    assert await store.read(nu.list(init.boot_list().keys())) == []
    assert await store.read(nu.list(init.held_list().keys())) == []
    # Idempotent, and an edited boot list is left as it is.
    p = await made_plane(store)
    await store.run(nuspace.atomic(init.boot(p)))
    await store.run(init.ensure())
    assert await named(store, init.NAME) == init_id
    assert await cells_of(store, init.NAME) == [main]
    assert await store.read(nu.list(init.boot_list().keys())) == [p]


async def test_install_trees_add_their_plane_once_and_boot_it(store):
    await installed(store)
    ids = {name: await named(store, name) for name in (PARKED,)}
    assert all(re.fullmatch(r"[a-z]+-[a-z]+-[1-9A-HJ-NP-Za-km-z]{6}", pid) for pid in ids.values())
    for pid in ids.values():
        node = await store.read(Space.nodes[pid].extract())
        assert (node["system"], node["prog"]) == (True, PROG)
    assert await store.read(Space.nodes[await park(store)].prog) == PARK_PROG
    assert set(await store.read(nu.list(init.boot_list().keys()))) == set(ids.values())
    # Safe to run again.
    await installed(store)
    assert {name: await named(store, name) for name in ids} == ids
    assert await cells_of(store, PARKED) == [await park(store)]


async def test_an_install_tree_may_give_its_prog_and_spec_and_stay_off_the_boot_list(store):
    await store.run(init.ensure())
    await store.run(init.install(".folder", (), boot=False, prog=PROG, spec="pkg..folder"))
    pid = await named(store, ".folder")
    node = await store.read(Space.nodes[pid].extract())
    assert (node["system"], node["prog"], node["spec"]) == (True, PROG, "pkg..folder")
    assert await store.read(Space.indexes.by_spec["pkg..folder"].ids.contains(pid)) is True
    assert await cells_of(store, ".folder") == []
    assert await store.read(nu.list(init.boot_list().keys())) == []


async def test_an_install_tree_gives_each_cell_its_classes_and_a_web_cell_ui(store):
    await store.run(init.ensure())
    cells = (("main", PROG), ("view", PROG, ("web", "wide")), ("job", PROG, ["gpu"]))
    await store.run(init.install(".tools", cells, prog=PROG))
    ids = await cells_of(store, ".tools")
    rows = [await store.read(Space.nodes[c].extract()) for c in ids]
    assert [(r["classes"], r["fabrics"]) for r in rows] == [
        ([], []),
        (["web", "wide"], ["ui"]),
        (["gpu"], []),
    ]


async def test_an_install_tree_takes_its_cells_and_boot_as_terms(store):
    await store.run(init.ensure())
    cells = nu.List.of(nu.Literal(("main", PROG)))
    await store.run(init.install(nu.Str(".t") + "ools", cells, prog=PROG, boot=nu.Bool(False)))
    assert len(await cells_of(store, ".tools")) == 1
    assert await store.read(nu.list(init.boot_list().keys())) == []


async def test_start_asks_for_one_init_run(store):
    await store.run(init.ensure())
    await store.run(init.start())
    await store.run(init.start())
    plane = init.plane_named(init.NAME)
    live = await store.read(Space.run_indexes.live_by_node[plane].ids.extract())
    (run,) = live
    assert await store.read(Space.runs[run].by) == init.START_BY


async def test_a_system_plane_cannot_be_removed(store):
    await installed(store)
    for name in (init.NAME, PARKED):
        with pytest.raises(Refused):
            await store.run(
                nuspace.atomic(nuspace.cell.remove(nuspace.Cell.from_id(await named(store, name))))
            )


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


async def test_boot_and_unboot_take_their_flags_as_terms(store):
    await installed(store)
    p = await made_plane(store)
    await store.run(nuspace.atomic(init.boot(p) >> init.boot(p, exists_ok=nu.Bool(True))))
    with pytest.raises(Exists):
        await store.run(nuspace.atomic(init.boot(p, exists_ok=nu.Bool(False))))
    await store.run(nuspace.atomic(init.unboot(p, missing_ok=nu.Bool(False))))
    with pytest.raises(Missing):
        await store.run(nuspace.atomic(init.unboot(p, missing_ok=nu.Bool(False))))
    await store.run(nuspace.atomic(init.unboot(p, missing_ok=nu.Bool(True))))


async def test_boot_refuses_a_missing_or_removed_plane(store):
    await installed(store)
    with pytest.raises(Missing):
        await store.run(nuspace.atomic(init.boot("nope")))
    p = await made_plane(store)
    await store.run(nuspace.atomic(nuspace.cell.remove(nuspace.Cell.from_id(p))))
    with pytest.raises(Removed):
        await store.run(nuspace.atomic(init.boot(p)))


async def test_hold_and_release(store):
    await installed(store)
    p = await made_plane(store)
    await store.run(nuspace.atomic(init.hold(p) >> init.hold(p)))
    assert await store.read(init.held_list().extract()) == {p: True}
    # Held is apart from booted: the boot list is left as it is.
    assert await store.read(init.boot_list()[p].exists()) is False
    await store.run(nuspace.atomic(init.release(p) >> init.release(p)))
    assert await store.read(init.held_list().extract()) == {}
