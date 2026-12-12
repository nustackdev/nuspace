"""What wakes a tab's feeds: each watches the keys of what it shows, and ships that alone.

One tab over a fake session: panes ``xa`` and ``xb`` on web planes ``pa``
and ``pb`` under ``top``, a desk linking both, ``top`` open in the sidebar,
and plane ``z`` (with a cell) under root, neither open nor shown. A feed
watches a node's own slots, a plane's ``Children.modified_at`` or one
chain to root, never a space-wide pattern, so a write ships what it
changed where it is shown and nothing anywhere else.

Verifies:
- a cell edit reships that one cell; a meta write ships nothing at all
- a cell added, moved or renamed in one plane reships that pane's order
  (and the new cell), never the other pane, the sidebar or the titles
- a write in a plane no feed shows wakes nothing
- a reorder of planes reships the branch's order alone; a rename reships
  the trails and one sidebar row, a pane's head only for its own plane
- an icon above reships the trails and the row; a class flips the viewer
- a removal above turns a pane absent and a restore brings it back; a
  removed plane leaves the desk titles and comes back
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

PANES = {"xa": "pa", "xb": "pb"}


async def _until(check, timeout: float = 5.0) -> None:
    deadline = asyncio.get_running_loop().time() + timeout
    while not check():
        assert asyncio.get_running_loop().time() < deadline, "timed out"
        await asyncio.sleep(0.01)


async def do(store, term):
    return await store.run(nuspace.atomic(term))


def _link(plane: str) -> dict:
    return {"kind": "plane", "original": {"plane": plane, "params": {}}}


#: A desk linking the two planes the panes show.
DESK = {"name": "Both", "items": [{"id": "k3x9ab", **_link("pa")}, {"id": "q7m2zz", **_link("pb")}]}


def _titles(session) -> dict:
    got = session.writes("set_titles")
    return got[-1]["titles"] if got else {}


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
    """What shipped since frame ``since``: ``{(where, op): count}``, ``where`` a pane id or the node."""
    out: dict[tuple, int] = {}
    for f in session.frames[since:]:
        if not isinstance(f.payload, dict) or "op" not in f.payload:
            continue
        ref = tuple(f.ref)
        where = ref[2] if ref[:2] == ("viewer", "panes") else ref[0]
        key = (where, f.payload["op"])
        out[key] = out.get(key, 0) + 1
    return out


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
        await _until(lambda: session.writes("set_branch"), BOOT_TIMEOUT)
        session.notify(
            ("viewer", "ops", "planes.open"),
            {"pane_ids": list(PANES), "planes": PANES, "params": {}},
        )
        session.notify(("desks", "ops", "desk.create"), {"desk_id": "abcd1234", "desk": DESK})
        await _until(
            lambda: (
                all(session.cells(p) and session.pane(p, "set_trail") for p in PANES)
                and len(_titles(session)) == 2
                and "pa" in session.tree()
            ),
            BOOT_TIMEOUT,
        )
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


async def test_a_cell_edit_reships_that_one_cell(store, tab):
    got = await _after(store, tab, nuspace.cell.set_prog("c_pa", "x = 2"))
    assert got == {("xa", "set_cell"): 1}
    assert tab.cells("xa")[0]["source"] == "x = 2"


async def test_a_meta_write_ships_nothing(store, tab):
    assert await _after(store, tab, nuspace.cell.set_meta("c_pa", {"k": 1})) == {}
    assert await _after(store, tab, nuspace.cell.set_meta("pa", {"k": 1})) == {}


async def test_a_cell_added_in_one_plane_reships_its_order_and_the_new_cell_only(store, tab):
    got = await _after(store, tab, fixed.cell("pa", "y = 1", id="c_new", name="two"))
    assert got == {("xa", "set_order"): 1, ("xa", "set_cell"): 1}
    assert [c["id"] for c in tab.cells("xa")] == ["c_pa", "c_new"]


async def test_a_cell_moved_or_renamed_reships_the_order_alone(store, tab):
    await do(store, fixed.cell("pa", "y = 1", id="c_new", name="two"))
    await _quiet(tab)
    moved = nuspace.cell.move(nuspace.Cell.from_id("c_new"), before="c_pa")
    assert await _after(store, tab, moved) == {("xa", "set_order"): 1}
    assert [c["id"] for c in tab.cells("xa")] == ["c_new", "c_pa"]
    renamed = nuspace.cell.rename(nuspace.Cell.from_id("c_pa"), "first")
    assert await _after(store, tab, renamed) == {("xa", "set_order"): 1}
    assert tab.cells("xa")[1]["name"] == "first"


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
    assert got == {("sidebar", "set_branch"): 1}
    assert tab.writes("set_branch")[-1]["rows"] == []
    assert tab.tree()["top"]["children"] == ["pb", "pa"]


async def test_a_rename_reships_the_trails_and_one_sidebar_row(store, tab):
    got = await _after(store, tab, nuspace.cell.rename(nuspace.Cell.from_id("top"), "Renamed"))
    assert got == {
        ("xa", "set_trail"): 1,
        ("xb", "set_trail"): 1,
        ("sidebar", "set_branch"): 1,
    }
    assert [r["id"] for r in tab.writes("set_branch")[-1]["rows"]] == ["top"]
    for pane in PANES:
        assert tab.pane(pane, "set_trail")[-1]["trail"][-1]["title"] == "Renamed"
    # The pane's own plane: its head, its row, the desk titles.
    got = await _after(store, tab, nuspace.cell.rename(nuspace.Cell.from_id("pb"), "Bee"))
    assert got == {
        ("xb", "set_head"): 1,
        ("sidebar", "set_branch"): 1,
        ("desks", "set_titles"): 1,
    }
    assert tab.pane("xb", "set_head")[-1]["title"] == "Bee"
    assert _titles(tab)["pb"]["title"] == "Bee"


async def test_an_icon_above_reships_the_trails_and_the_row(store, tab):
    got = await _after(store, tab, nuspace.cell.set_icon("top", "emoji:🌲"))
    assert got == {
        ("xa", "set_trail"): 1,
        ("xb", "set_trail"): 1,
        ("sidebar", "set_branch"): 1,
    }
    assert tab.tree()["top"]["icon"] == "emoji:🌲"


async def test_a_class_flips_the_viewer(store, tab):
    await do(store, nuspace.cell.set_classes("pb", []))
    await _until(lambda: tab.pane("xb", "set_head")[-1]["viewer"] == "inspector")
    await _until(lambda: tab.pane("xb", "set_plane_info"))
    await do(store, nuspace.cell.set_classes("pb", ["web"]))
    await _until(lambda: tab.pane("xb", "set_head")[-1]["viewer"] == "web")


async def test_a_removal_above_turns_a_pane_absent_and_a_restore_brings_it_back(store, tab):
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("top")))
    for pane in PANES:
        await _until(lambda p=pane: tab.pane(p, "set_absent"))
    await _until(lambda: _titles(tab) == {})
    await _until(lambda: "top" not in tab.tree())
    heads = len(tab.pane("xb", "set_head"))
    await do(store, nuspace.cell.restore(nuspace.Cell.from_id("top")))
    await _until(lambda: len(tab.pane("xb", "set_head")) > heads)
    assert tab.pane("xb", "set_head")[-1]["title"] == "PB"
    await _until(lambda: set(_titles(tab)) == {"pa", "pb"})
    await _until(lambda: "top" in tab.tree())


async def test_a_removed_plane_leaves_the_titles_and_comes_back(store, tab):
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("pa")))
    await _until(lambda: set(_titles(tab)) == {"pb"})
    await do(store, nuspace.cell.restore(nuspace.Cell.from_id("pa")))
    await _until(lambda: set(_titles(tab)) == {"pa", "pb"})
