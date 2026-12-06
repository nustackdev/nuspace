"""What wakes a tab's feeds: writes under one plane stay with that plane.

Descendant watches name logical paths (an entry's ``name``, its
``removed_at``) and the views layer delivers them through the ordered
entries, so a feed watches the rows it shows instead of a broad signal
(every plane's ``version``, ``modified_at``, the removal log). One tab, two
panes on two planes, a desk linking both, over a fake session.

Verifies:
- A cell added, edited or moved in plane A reships A's pane and never B's
  head, trail, cells, statuses or plane info, nor the desk titles.
- What updates live still does: a rename reships the trails and titles, a
  plane removed above a pane turns it absent and a restore brings it back,
  a removed plane leaves the titles and comes back on restore.
- The sidebar still hears a reorder in any plane (it keeps the planes'
  ``version`` for that).
"""

from __future__ import annotations

import asyncio

import pytest
from _support import fixed
from _support.roles import install_roles

import nu
import nuspace
from nuspace.shapes import ROOT
from nuspace.web.driver import ensure_favorites
from nuspace.web.specs import Specs, listing
from nustd.ui.core import OP_NOTIFY, Frame, WsSession
from nustd.ui.core.session import Session


SPECS = Specs(packages=["testing"])
nu.run(listing(SPECS))

#: A plane's prog: it runs no cell.
PROG = "def out():\n    return nu.Noop()\n"

#: A tab compiles its whole term before the first frame, slow on a loaded machine.
BOOT_TIMEOUT = 30.0

#: How long a feed gets to (wrongly) reship after the write it must not hear.
QUIET = 0.3

#: What one pane ships, each from its own watch.
PANE_OPS = ("set_head", "set_trail", "set_cells", "set_status", "set_plane_info")


class FakeSession(WsSession):
    """A session with no socket: frames sent are kept, notifies are fired by hand."""

    def __init__(self) -> None:
        super().__init__(ws=None)
        self.frames: list[Frame] = []

    async def send(self, frame: Frame) -> None:
        self.frames.append(frame)

    def notify(self, path: tuple[str, ...], payload: dict) -> None:
        self._dispatch(Frame(OP_NOTIFY, ref=path, payload=payload))

    def writes(self, op: str, at: tuple[str, ...] | None = None) -> list[dict]:
        return [
            f.payload
            for f in self.frames
            if isinstance(f.payload, dict)
            and f.payload.get("op") == op
            and (at is None or tuple(f.ref) == at)
        ]

    def pane(self, pane: str, op: str) -> list[dict]:
        return self.writes(op, ("viewer", "panes", pane))

    def counts(self, pane: str) -> dict[str, int]:
        """How many times each of the pane's feeds shipped, and the desk titles."""
        got = {op: len(self.pane(pane, op)) for op in PANE_OPS}
        got["set_titles"] = len(self.writes("set_titles"))
        return got


async def _until(check, timeout: float = 3.0) -> None:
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


@pytest.fixture
async def tab(store):
    """Planes ``pa`` and ``pb`` under ``top``, a cell each, open in panes ``xa`` and ``xb``, both on a desk."""
    from nuspace.web.device import connection

    await store.run(install_roles())
    await store.run(ensure_favorites())
    await do(store, fixed.plane(ROOT, PROG, id="top", name="Top"))
    for pid in ("pa", "pb"):
        await do(store, fixed.plane("top", PROG, id=pid, name=pid.upper()))
        await do(store, fixed.cell(pid, "x = 1", id=f"c_{pid}", name=f"one_{pid}"))
    session = FakeSession()
    ctx = store.ctx.bind(Session, session)
    task = asyncio.create_task(nu.arun(connection(nu.Str("s1"), specs=SPECS), ctx))
    try:
        await _until(lambda: session.writes("set_tree"), BOOT_TIMEOUT)
        planes = {"xa": "pa", "xb": "pb"}
        session.notify(
            ("viewer", "ops", "planes.open"),
            {"pane_ids": list(planes), "planes": planes, "params": {}},
        )
        session.notify(("desks", "ops", "desk.create"), {"desk_id": "abcd1234", "desk": DESK})
        await _until(
            lambda: (
                all(session.pane(p, op) for p in planes for op in PANE_OPS)
                and len(_titles(session)) == 2
            ),
            BOOT_TIMEOUT,
        )
        await _still(session, "xb")
        yield session
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


async def _still(session, pane: str, timeout: float = 10.0) -> None:
    """Wait until nothing of ``pane`` ships for :data:`QUIET`: a layout heal reships once after open."""
    deadline = asyncio.get_running_loop().time() + timeout
    seen = session.counts(pane)
    while True:
        await asyncio.sleep(QUIET)
        now = session.counts(pane)
        if now == seen:
            return
        assert asyncio.get_running_loop().time() < deadline, "never settled"
        seen = now


def _titles(session) -> dict:
    got = session.writes("set_titles")
    return got[-1]["titles"] if got else {}


def _roots(session) -> list[str]:
    """The planes right under root, as the last tree shipped lists them."""
    return session.writes("set_tree")[-1]["planes"][0]["children"]


async def _settled(session, pane: str, check) -> None:
    """Wait until ``pane``'s cells show ``check`` true, then a while for any stray reship."""
    await _until(lambda: check(session.pane(pane, "set_cells")[-1]["cells"]))
    await asyncio.sleep(QUIET)


async def test_a_cell_added_in_one_plane_reships_nothing_of_the_other(store, tab):
    before = tab.counts("xb")
    await do(store, fixed.cell("pa", "y = 1", id="c_new", name="two"))
    await _settled(tab, "xa", lambda cells: [c["id"] for c in cells] == ["c_pa", "c_new"])
    assert tab.counts("xb") == before


async def test_a_cell_edited_in_one_plane_reships_nothing_of_the_other(store, tab):
    before = tab.counts("xb")
    await do(store, nuspace.cell.set_prog("c_pa", "x = 2"))
    await _settled(tab, "xa", lambda cells: cells[0]["source"] == "x = 2")
    assert tab.counts("xb") == before


async def test_a_cell_moved_in_one_plane_reships_nothing_of_the_other(store, tab):
    await do(store, fixed.cell("pa", "y = 1", id="c_new", name="two"))
    await _settled(tab, "xa", lambda cells: len(cells) == 2)
    before = tab.counts("xb")
    trees = len(tab.writes("set_tree"))
    await do(store, nuspace.cell.move(nuspace.Cell.from_id("c_new"), before="c_pa"))
    await _settled(tab, "xa", lambda cells: [c["id"] for c in cells] == ["c_new", "c_pa"])
    assert tab.counts("xb") == before
    # The sidebar keeps every plane's version: a move anywhere reships its tree.
    assert len(tab.writes("set_tree")) > trees


async def test_a_reorder_of_planes_reships_the_tree(store, tab):
    await do(store, fixed.plane(ROOT, PROG, id="z1", name="Z1"))
    await _until(lambda: _roots(tab)[-2:] == ["top", "z1"])
    await do(store, nuspace.cell.move(nuspace.Cell.from_id("z1"), before="top"))
    await _until(lambda: _roots(tab)[-2:] == ["z1", "top"])


async def test_a_rename_still_reships_the_trails_and_the_titles(store, tab):
    await do(store, nuspace.cell.rename(nuspace.Cell.from_id("top"), "Renamed"))
    for pane in ("xa", "xb"):
        await _until(lambda p=pane: tab.pane(p, "set_trail")[-1]["trail"][-1]["title"] == "Renamed")
    await do(store, nuspace.cell.rename(nuspace.Cell.from_id("pb"), "Bee"))
    await _until(lambda: tab.pane("xb", "set_head")[-1].get("title") == "Bee")
    await _until(lambda: _titles(tab).get("pb", {}).get("title") == "Bee")


async def test_a_removal_above_turns_a_pane_absent_and_a_restore_brings_it_back(store, tab):
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("top")))
    for pane in ("xa", "xb"):
        await _until(lambda p=pane: tab.pane(p, "set_absent"))
    await _until(lambda: _titles(tab) == {})
    heads = len(tab.pane("xb", "set_head"))
    await do(store, nuspace.cell.restore(nuspace.Cell.from_id("top")))
    await _until(lambda: len(tab.pane("xb", "set_head")) > heads)
    assert tab.pane("xb", "set_head")[-1]["title"] == "PB"
    await _until(lambda: set(_titles(tab)) == {"pa", "pb"})


async def test_a_removed_plane_leaves_the_titles_and_comes_back(store, tab):
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("pa")))
    await _until(lambda: set(_titles(tab)) == {"pb"})
    await do(store, nuspace.cell.restore(nuspace.Cell.from_id("pa")))
    await _until(lambda: set(_titles(tab)) == {"pa", "pb"})
