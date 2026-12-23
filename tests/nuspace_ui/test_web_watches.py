"""What wakes a tab's feeds: each watches the keys of what it shows, and ships that alone.

One tab over a fake session: slots ``xa`` and ``xb`` on web planes ``pa``
and ``pb`` under ``top``, the browser watching each slot's cell's node and
entry, ``c_pa``'s source and the entries and nodes of ``top``, ``pa`` and
``pb`` (SpaceRef ``watch``), a desk linking both, ``top`` open in the
sidebar, and plane ``z`` (with a cell) under root, neither open nor
watched. A feed watches a node's own slots, one entry, a plane's child
planes index (the sidebar's open branches) or one chain to root, never a
space-wide pattern and never a plane's membership, so a write ships what
it changed where it is watched and nothing anywhere else.

Verifies:
- a watched cell's edit reships its source row alone; a meta write ships nothing at all
- a cell added to a shown plane ships nothing until the browser watches it,
  and a plane's size never moves what a slot costs
- a watched cell renamed reships its entry alone; a move ships nothing
- a write in a plane no feed shows wakes nothing
- a key let go ends its arm, and watched again brings it back
- a reorder of planes ships one ``tree.insert`` alone; a rename reships
  each watched entry whose path it moves, once, and never a slot
- an icon above reships its node row; a class change reships the row and
  turns the explorer on and off
- a removal above turns the slots absent and marks the entries below it
  removed, and a restore brings them back
"""

from __future__ import annotations

import asyncio

import pytest
from _support import fixed
from _support.roles import install_roles
from _support.session import FakeSession

import nu
import nuspace
from nuspace.shapes import ROOT
from nuspace.web.device.driver import ensure_favorites
from nuspace.web.ops.specs import scan
from nustd.ui.core.session import Session


#: The in-memory navigator notifies per write, not per commit: frame counts are asserted on sqlite.
STORES = ("sqlite",)

#: A plane's prog: it runs no cell.
PROG = "def out():\n    return nu.Noop()\n"

#: A tab compiles its whole term before the first frame, slow on a loaded machine.
BOOT_TIMEOUT = 30.0

#: How long a feed gets to (wrongly) ship after the write it must not hear.
QUIET = 0.4

SLOTS = {"xa": "pa", "xb": "pb"}

#: The cell each slot shows.
SHOWN = {"xa": "c_pa", "xb": "c_pb"}


async def _until(check, timeout: float = 5.0) -> None:
    deadline = asyncio.get_running_loop().time() + timeout
    while not check():
        assert asyncio.get_running_loop().time() < deadline, "timed out"
        await asyncio.sleep(0.01)


async def do(store, term):
    return await store.run(nuspace.atomic(term))


def _link(plane: str) -> dict:
    return {"kind": "plane", "original": {"plane": plane, "params": {}}}


#: A desk linking the two planes the slots show.
DESK = {"name": "Both", "items": [{"id": "k3x9ab", **_link("pa")}, {"id": "q7m2zz", **_link("pb")}]}


def _frames(session) -> int:
    return len(session.frames)


async def _quiet(session, timeout: float = 15.0) -> None:
    """Wait until the tab ships nothing for :data:`QUIET`."""
    deadline = asyncio.get_running_loop().time() + timeout
    seen = _frames(session)
    while True:
        await asyncio.sleep(QUIET)
        now = _frames(session)
        if now == seen:
            return
        assert asyncio.get_running_loop().time() < deadline, "never settled"
        seen = now


def _shipped(session, since: int) -> dict[tuple, int]:
    """What shipped since frame ``since``: ``{(where, op): count}``, ``where`` a slot id or the node."""
    out: dict[tuple, int] = {}
    for f in session.frames[since:]:
        if not isinstance(f.payload, dict) or "op" not in f.payload:
            continue
        ref = tuple(f.ref)
        where = ref[2] if ref[:2] == ("shell", "slots") else ref[0]
        key = (where, f.payload["op"])
        out[key] = out.get(key, 0) + 1
    return out


#: What the browser watches, by table: the slots' cells, and the planes above them.
WATCHED = {
    "nodes": ["c_pa", "c_pb", "top", "pa", "pb"],
    "sources": ["c_pa"],
    "entries": ["/@pa/@c_pa", "/@pb/@c_pb", "/@top", "/@pa", "/@pb"],
}


def _framed(session) -> bool:
    """Every slot up, every watched row in, and the tree in."""
    return (
        all(session.slot(s, "set_slot") for s in SLOTS)
        and all(set(keys) <= set(session.rows(t)) for t, keys in WATCHED.items())
        and "pa" in session.tree()
    )


@pytest.fixture
async def tab(store):
    """Web planes ``pa`` and ``pb`` under ``top``, a cell each, open in ``xa`` and ``xb``; ``z`` aside."""
    from nuspace.web.device.connection import connection

    await store.run(install_roles())
    await store.run(ensure_favorites())
    await do(store, fixed.plane(ROOT, PROG, id="top", name="Top"))
    for pid in ("pa", "pb"):
        await do(store, fixed.plane("top", PROG, id=pid, name=pid.upper(), classes=["web"]))
        await do(store, fixed.cell(pid, "x = 1", id=f"c_{pid}", name=f"one_{pid}"))
    await do(store, fixed.plane(ROOT, PROG, id="z", name="Z"))
    await do(store, fixed.cell("z", "x = 1", id="c_z", name="one_z"))
    session = FakeSession()
    ctx = store.ctx.bind(Session, session)
    task = asyncio.create_task(nu.arun(scan(["testing"]) >> connection(nu.Str("s1")), ctx))
    try:
        await _until(lambda: session.writes("tree.insert"), BOOT_TIMEOUT)
        session.open_slots(xa="pa", xb="pb")
        await _until(lambda: all(session.slot(s, "set_slot") for s in SLOTS), BOOT_TIMEOUT)
        for table, keys in WATCHED.items():
            session.watch(table, *keys)
        await _until(lambda: _framed(session), BOOT_TIMEOUT)
        await _quiet(session)
        session.notify(("desks", "ops", "desk.create"), {"desk_id": "abcd1234", "desk": DESK})
        await _until(lambda: "abcd1234" in session.desks()[1], BOOT_TIMEOUT)
        await _quiet(session)
        yield session
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


async def _after(store, session, term) -> dict[tuple, int]:
    """``term`` written, then what the tab shipped for it once it went quiet."""
    since = _frames(session)
    await do(store, term)
    await _quiet(session)
    return _shipped(session, since)


async def test_a_watched_cell_edit_reships_its_source_alone(store, tab):
    got = await _after(store, tab, nuspace.cell.set_prog("c_pa", "x = 2"))
    assert got == {("space", "set_rows"): 1}
    assert tab.writes("set_rows")[-1] == {
        "op": "set_rows",
        "table": "sources",
        "rows": {"c_pa": {"id": "c_pa", "source": "x = 2"}},
    }


async def test_a_meta_write_ships_nothing(store, tab):
    assert await _after(store, tab, nuspace.cell.set_meta("c_pa", {"k": 1})) == {}
    assert await _after(store, tab, nuspace.cell.set_meta("pa", {"k": 1})) == {}


async def test_a_cell_added_ships_nothing_until_it_is_watched(store, tab):
    """No membership is read: the plane's prog says what shows, the browser asks for its rows."""
    got = await _after(store, tab, fixed.cell("pa", "y = 1", id="c_new", name="two"))
    assert got == {}
    since = _frames(tab)
    tab.watch("nodes", "c_new")
    tab.watch("entries", "/@pa/@c_new")
    await _until(lambda: "/@pa/@c_new" in tab.entries() and "c_new" in tab.nodes())
    await _quiet(tab)
    assert _shipped(tab, since) == {("space", "set_rows"): 2}
    assert tab.entries()["/@pa/@c_new"]["path"] == "/Top/PA/two"


async def test_a_slot_costs_what_it_watches_never_its_planes_size(store, tab):
    """A plane of many cells, two watched: the open ships what a plane of two would."""

    async def opened(slot: str, plane: str, cells: int) -> dict[tuple, int]:
        await do(store, fixed.plane(ROOT, PROG, id=plane, name=plane, classes=["web"]))
        for i in range(cells):
            await do(store, fixed.cell(plane, "x = 1", id=f"{plane}_{i}", name=f"c{i}"))
        await _quiet(tab)
        since = _frames(tab)
        tab.open_slots(xa="pa", xb="pb", **{slot: plane})
        await _until(lambda: tab.slot(slot, "set_slot"))
        keys = [f"/@{plane}/@{plane}_0", f"/@{plane}/@{plane}_1"]
        tab.watch("entries", *keys)
        await _until(lambda: set(keys) <= set(tab.entries()))
        await _quiet(tab)
        return {k: v for k, v in _shipped(tab, since).items() if k[0] in (slot, "space")}

    small = await opened("xs", "small", 2)
    big = await opened("xl", "big", 60)
    assert {(k[1]): v for k, v in small.items()} == {(k[1]): v for k, v in big.items()}
    # And a write to a cell no one watches wakes nothing.
    assert await _after(store, tab, nuspace.cell.set_prog("big_40", "x = 2")) == {}


async def test_a_watched_cell_renamed_reships_its_entry_and_a_move_nothing(store, tab):
    await do(store, fixed.cell("pa", "y = 1", id="c_new", name="two"))
    await _quiet(tab)
    moved = nuspace.cell.move(nuspace.Cell.from_id("c_pa"), after="c_new")
    assert await _after(store, tab, moved) == {}
    renamed = nuspace.cell.rename(nuspace.Cell.from_id("c_pa"), "first")
    assert await _after(store, tab, renamed) == {("space", "set_rows"): 1}
    assert tab.entries()["/@pa/@c_pa"]["name"] == "first"


async def test_a_write_in_a_plane_no_feed_shows_wakes_nothing(store, tab):
    for term in (
        fixed.cell("z", "y = 1", id="c_z2", name="two"),
        nuspace.cell.set_prog("c_z", "x = 3"),
        nuspace.cell.rename(nuspace.Cell.from_id("c_z"), "renamed"),
        nuspace.cell.move(nuspace.Cell.from_id("c_z2"), before="c_z"),
        nuspace.cell.remove(nuspace.Cell.from_id("c_z2")),
        nuspace.cell.set_icon("c_z", "emoji:🌱"),
    ):
        assert await _after(store, tab, term) == {}


async def test_a_reorder_of_planes_reships_the_branch_order_alone(store, tab):
    got = await _after(store, tab, nuspace.cell.move(nuspace.Cell.from_id("pb"), before="pa"))
    assert got == {("space", "tree.insert"): 1}
    assert tab.writes("tree.insert")[-1] == {
        "op": "tree.insert",
        "parent": "top",
        "ids": ["pb"],
        "after": "",
    }
    assert tab.tree()["top"]["children"] == ["pb", "pa"]


async def test_a_cell_added_to_an_open_branch_ships_nothing(store, tab):
    """A branch follows its child planes only: a cell in the plane wakes it, if at all, to ship nothing."""
    assert await _after(store, tab, fixed.cell("top", "y = 1", id="c_top", name="cell")) == {}


async def test_a_key_let_go_ends_its_arm_and_watched_again_comes_back(store, tab):
    tab.watch("sources", "c_pa", on=False)
    await _quiet(tab)
    # Its arm is gone: a write to it ships nothing.
    assert await _after(store, tab, nuspace.cell.set_prog("c_pa", "x = 5")) == {}
    since = _frames(tab)
    tab.watch("sources", "c_pa")
    await _until(lambda: tab.rows("sources")["c_pa"]["source"] == "x = 5")
    await _quiet(tab)
    assert _shipped(tab, since) == {("space", "set_rows"): 1}


async def test_a_rename_reships_each_watched_entry_whose_path_it_moves(store, tab):
    # ``top`` sits above every watched entry: five rows, once each. No slot, no tree.
    got = await _after(store, tab, nuspace.cell.rename(nuspace.Cell.from_id("top"), "Renamed"))
    assert got == {("space", "set_rows"): 5}
    assert tab.entries()["/@top"]["name"] == "Renamed"
    assert tab.entries()["/@pa/@c_pa"]["path"] == "/Renamed/PA/one_pa"
    # A slot's own plane: its entry and its cell's. The trail ids never moved.
    got = await _after(store, tab, nuspace.cell.rename(nuspace.Cell.from_id("pb"), "Bee"))
    assert got == {("space", "set_rows"): 2}
    assert tab.tree()["pb"]["name"] == "Bee"


async def test_an_icon_above_reships_its_node_row(store, tab):
    got = await _after(store, tab, nuspace.cell.set_icon("top", "emoji:🌲"))
    assert got == {("space", "set_rows"): 1}
    assert tab.tree()["top"]["icon"] == "emoji:🌲"


async def test_a_class_change_reships_the_row_and_turns_the_explorer_on_and_off(store, tab):
    await do(store, nuspace.cell.set_classes("pb", []))
    await _until(lambda: tab.nodes()["pb"]["classes"] == [])
    await _until(lambda: tab.slot("xb", "explorer.info"))
    await _until(lambda: tab.held("xb")["cards"] == ["c_pb"])
    await _quiet(tab)
    assert tab.slot("xa", "explorer.info") == []
    info = tab.held("xb")["explorer"]
    assert info["plane_id"] == "pb" and info["cells"] == 1
    assert tab.held("xb")["more"] is False
    pushed = len(tab.slot("xb", "explorer.info"))
    await do(store, nuspace.cell.set_classes("pb", ["web"]))
    await _until(lambda: tab.nodes()["pb"]["classes"] == ["web"])
    # Off the explorer, its cards are cleared.
    await _until(lambda: tab.held("xb")["cards"] == [])
    await _quiet(tab)
    assert len(tab.slot("xb", "explorer.info")) == pushed


async def test_a_removal_above_turns_the_slots_absent_and_a_restore_brings_them_back(store, tab):
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("top")))
    for slot in SLOTS:
        await _until(lambda s=slot: (tab.held(s)["fallback"] or {}).get("reason") == "absent")
    below = WATCHED["entries"]
    await _until(lambda: all(tab.entries()[k]["removed"] for k in below))
    await _until(lambda: "top" not in tab.tree())
    await do(store, nuspace.cell.restore(nuspace.Cell.from_id("top")))
    for slot in SLOTS:
        await _until(lambda s=slot: tab.held(s)["fallback"] is None)
    await _until(lambda: not any(tab.entries()[k]["removed"] for k in below))
    assert tab.entries()["/@pb"]["name"] == "PB"
    await _until(lambda: "top" in tab.tree())
