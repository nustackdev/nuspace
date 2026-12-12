"""``nuspace.web.ops.layout``: the areas' shape and the reconcile, ``get`` / ``set``, the viewer's drop, and the pane.

The ops are bare terms, run here inside ``nuspace.atomic`` as a caller
would (the drop, ``cell.transfer`` then ``web.set_view(layout=)``, brackets
itself). The pane runs in one tab over a fake session, as ``test_web.py``.
"""

from __future__ import annotations

import asyncio
import copy
import json
from pathlib import Path

import pytest
from _support import fixed
from _support.made import MADE
from _support.session import FakeSession as _FakeSession

import nu
import nuspace
import nuspace.web as web
import nustd.kv
from nuspace import Cell
from nuspace.errors import Missing, Refused, Removed
from nuspace.shapes import ROOT
from nuspace.utils.tree import parent_of
from nuspace.web.ops.layout.model import AREAS, layout_problem, reconcile, rows_problem, swapped
from nuspace.web.ops.specs import scan
from nuspace.web.shapes import Web
from nuspace.web.ui.viewer.feed import _transfer
from nustd.ui.core.session import Session


#: Run on both backends: in memory, and the space's sqlite files.
STORES = ("memory", "sqlite")

L = web.layout


def cell(c: str) -> dict:
    return {"kind": "cell", "cell": c}


def strip(*columns: list[str], shares: list[float] | None = None) -> dict:
    """A strip of ``columns``, each a list of cells, at ``shares`` (even when left out)."""
    held = shares or [1 / len(columns)] * len(columns)
    return {
        "kind": "strip",
        "columns": [{"cells": list(c), "share": s} for c, s in zip(columns, held, strict=True)],
    }


def areas(**held: list[dict]) -> dict[str, list[dict]]:
    """A layout with every area, ``held`` given, the rest empty: what get and set_order give."""
    return {area: held.get(area, []) for area in AREAS}


def body(*rows: dict) -> dict[str, list[dict]]:
    """A layout of ``rows`` in body, every other area empty."""
    return areas(body=list(rows))


def rb(layout: object, cells: list[str]) -> list[dict]:
    """The reconcile's body: the rows the older list layout tests check."""
    return reconcile(layout, cells)["body"]


def shown(rows: list[dict]) -> list:
    """Rows as ``cell`` per cell row and ``[[cells], ...]`` per strip: what the eye sees."""
    return [r["cell"] if r["kind"] == "cell" else [c["cells"] for c in r["columns"]] for r in rows]


async def do(store, term):
    return await store.run(nuspace.atomic(term))


#: A plane's prog: it runs no cell.
PROG = "def out():\n    return nu.Noop()\n"


async def plane(store, pid: str, *cells: str, **kw) -> None:
    """A plane under root named after its id, with ``cells``."""
    await do(store, fixed.plane(ROOT, PROG, id=pid, name=pid, **kw))
    for c in cells:
        await do(store, fixed.cell(pid, "x = 1", id=c, fabrics=[]))


async def get(store, pid: str = "p1") -> dict[str, list[dict]]:
    """The layout through ``get``, in its own commit: it may heal the slot."""
    return await store.made(nuspace.atomic(L.get(pid, into=MADE)))


async def stored(store, pid: str = "p1") -> dict | list | None:
    """The raw slot, None when never written. Only a test reads it."""
    slot = Web.views[pid].layout
    return await store.read(nu.If(slot.exists(), slot, None))


# --- The model: shape --------------------------------------------------------------------


def test_cell_rows_and_strips_are_a_layout():
    assert rows_problem([]) == ""
    assert rows_problem([cell("c1"), strip(["c2", "c3"], ["c4"], shares=[0.7, 0.3])]) == ""
    # One cell in a strip, or a cell twice, is on the shape: the reconcile's to fix.
    assert rows_problem([strip(["c1"]), cell("c1")]) == ""


@pytest.mark.parametrize(
    ("held", "said"),
    [
        ("nope", "layout is not a list of rows"),
        ([1], "row 0 is not a dict"),
        ([{"kind": "plane", "cell": "c1"}], "row 0 kind is not"),
        ([cell("c1"), {"kind": "cell"}], "row 1 has keys"),
        ([{"kind": "cell", "cell": "c1", "id": "x"}], "row 0 has keys"),
        ([{"kind": "cell", "cell": ""}], "row 0 cell is not a cell id"),
        ([{"kind": "strip", "columns": []}], "row 0 has no columns"),
        ([strip(["c1"], ["c2"], shares=[0.5, 0.4])], "row 0 shares do not sum to 1"),
        ([strip(["c1"], ["c2"], shares=[0, 1])], "row 0 column 0 share is not a number"),
        ([strip([], ["c2", "c3"])], "row 0 column 0 cells is not a list of cell ids"),
        ([{"kind": "strip", "columns": [{"cells": ["c1"]}]}], "row 0 column 0 has keys"),
    ],
)
def test_rows_off_the_shape_say_why(held, said):
    assert rows_problem(held).startswith(said)


# --- The model: the reconcile ------------------------------------------------------------


def test_an_empty_layout_is_every_cell_its_own_row_in_body():
    assert reconcile([], ["c1", "c2", "c3"]) == body(cell("c1"), cell("c2"), cell("c3"))
    assert reconcile(None, ["c1"]) == body(cell("c1"))
    assert reconcile({}, ["c1"]) == body(cell("c1"))
    assert reconcile([], []) == areas()


def test_a_layout_in_step_with_the_cells_reads_back_as_it_is():
    rows = [strip(["c1", "c3"], ["c2"], shares=[0.3, 0.7]), cell("c4")]
    assert rb(rows, ["c4", "c3", "c2", "c1"]) == rows


def test_cells_no_longer_on_the_plane_go_by_the_strip_rules():
    rows = [cell("c1"), strip(["c2", "c3"], ["c4"], shares=[0.6, 0.4]), strip(["c5"], ["c6"])]
    # c1 removed: its row goes.
    assert shown(rb(rows, ["c2", "c3", "c4", "c5", "c6"])) == [
        [["c2", "c3"], ["c4"]],
        [["c5"], ["c6"]],
    ]
    # c4 out: its column goes, the share left rescales to 1.
    got = rb(rows, ["c1", "c2", "c3", "c5", "c6"])
    assert got[1] == strip(["c2", "c3"], shares=[1.0])
    # c2 and c3 out: the strip left with c4 alone is a cell row.
    assert rb(rows, ["c1", "c4", "c5", "c6"])[1] == cell("c4")
    # Every cell of a strip out: the strip goes.
    assert shown(rb(rows, ["c1", "c5", "c6"])) == ["c1", [["c5"], ["c6"]]]
    # A three column strip losing one: the two left keep their ratio.
    three = [strip(["a"], ["b"], ["c"], shares=[0.2, 0.2, 0.6])]
    shares = [c["share"] for c in rb(three, ["a", "c"])[0]["columns"]]
    assert shares == pytest.approx([0.25, 0.75])


def test_a_cell_in_two_places_stays_with_its_first_holder():
    rows = [strip(["c1"], ["c2"]), cell("c1"), strip(["c2", "c3"], ["c4"])]
    assert shown(rb(rows, ["c1", "c2", "c3", "c4"])) == [
        [["c1"], ["c2"]],
        [["c3"], ["c4"]],
    ]
    # Twice inside one strip.
    assert rb([strip(["c1", "c1"], ["c2"])], ["c1", "c2"]) == [strip(["c1"], ["c2"])]


def test_new_cells_go_last_in_cells_order():
    rows = [strip(["c1"], ["c2"])]
    assert shown(rb(rows, ["c3", "c1", "c4", "c2"])) == [[["c1"], ["c2"]], "c3", "c4"]


def test_a_row_off_the_shape_is_dropped_and_its_cells_go_last():
    rows = [{"kind": "x"}, cell("c2"), {"kind": "cell", "cell": "c1", "id": "x"}]
    assert rb(rows, ["c1", "c2"]) == [cell("c2"), cell("c1")]


def test_reconcile_is_pure():
    """New values only, inputs untouched, the same input the same output."""
    rows = [strip(["a", "gone"], ["b"], shares=[0.5, 0.5]), cell("a"), strip(["c"])]
    cells = ["c", "b", "a", "d"]
    frozen = copy.deepcopy(rows), list(cells)
    first = rb(rows, cells)
    for _ in range(3):
        assert rb(rows, cells) == first
    assert (rows, cells) == frozen
    # Nothing in the answer is a piece of the input: changing it changes nothing given.
    kept = rb([strip(["a"], ["b"])], ["a", "b"])
    given = [strip(["a"], ["b"])]
    out = rb(given, ["a", "b"])
    out[0]["columns"][0]["cells"].append("z")
    assert given == kept


# --- The model: areas --------------------------------------------------------------------


def test_areas_are_a_layout_and_a_plain_list_is_one_too():
    assert layout_problem([]) == ""
    assert layout_problem([cell("c1")]) == ""
    assert layout_problem({}) == ""
    assert layout_problem(areas()) == ""
    held = {"top": [strip(["a"], ["b"])], "left": [cell("c")], "bottom": [cell("d")]}
    assert layout_problem(held) == ""


@pytest.mark.parametrize(
    ("held", "said"),
    [
        ("nope", "layout is not a dict of areas or a list of rows"),
        ([1], "row 0 is not a dict"),
        ({"middle": []}, "layout has areas ['middle']"),
        ({"body": "x"}, "body is not a list of rows"),
        ({"top": [{"kind": "x"}]}, "top row 0 kind is not"),
        ({"left": [strip(["a"], ["b"])]}, "left row 0 is a strip"),
        ({"right": [cell("a"), strip(["b"], ["c"])]}, "right row 1 is a strip"),
    ],
)
def test_areas_off_the_shape_say_why(held, said):
    assert layout_problem(held).startswith(said)


def test_the_reconcile_reads_the_areas_in_reading_order_with_one_seen_set():
    held = {
        "bottom": [cell("a")],
        "body": [cell("a"), cell("b")],
        "left": [cell("b"), cell("c")],
        "top": [strip(["c"], ["d"])],
    }
    # top, left, body, right, bottom: the first to hold a cell keeps it.
    assert reconcile(held, ["a", "b", "c", "d"]) == areas(
        top=[strip(["c"], ["d"])], left=[cell("b")], body=[cell("a")]
    )


def test_a_cell_no_area_holds_goes_last_in_body():
    held = {"top": [cell("a")], "right": [cell("b")]}
    assert reconcile(held, ["c", "b", "a"]) == areas(
        top=[cell("a")], right=[cell("b")], body=[cell("c")]
    )


def test_an_area_off_the_shape_goes_whole_and_its_cells_last_in_body():
    held = {"top": "nope", "body": [cell("b")], "middle": [cell("a")]}
    assert reconcile(held, ["a", "b"]) == body(cell("b"), cell("a"))


def test_a_strip_in_a_rail_goes_and_its_cells_last_in_body():
    held = {"left": [cell("a"), strip(["b"], ["c"])], "body": [cell("d")]}
    assert reconcile(held, ["a", "b", "c", "d"]) == areas(
        left=[cell("a")], body=[cell("d"), cell("b"), cell("c")]
    )
    # Held again later in reading order, the cells stay there.
    held = {"left": [strip(["b"], ["c"])], "right": [cell("b")]}
    assert reconcile(held, ["b", "c"]) == areas(right=[cell("b")], body=[cell("c")])


def test_the_strip_rules_run_in_every_area():
    held = {"bottom": [strip(["a", "gone"], ["b"], shares=[0.25, 0.75])], "right": [cell("gone")]}
    assert reconcile(held, ["a", "b"]) == areas(bottom=[strip(["a"], ["b"], shares=[0.25, 0.75])])
    held = {"top": [strip(["a"], ["gone"], ["b"], shares=[0.2, 0.2, 0.6])]}
    shares = [c["share"] for c in reconcile(held, ["a", "b"])["top"][0]["columns"]]
    assert shares == pytest.approx([0.25, 0.75])


def test_swapped_reads_a_token_as_the_id_in_every_area():
    held = {"top": [strip(["t"], ["a"])], "left": [cell("t")], "body": "odd"}
    assert swapped(held, "t", "c9") == {
        "top": [strip(["c9"], ["a"])],
        "left": [cell("c9")],
        "body": "odd",
    }
    # A plain list stays a list.
    assert swapped([cell("t"), cell("a")], "t", "c9") == [cell("c9"), cell("a")]
    assert swapped("odd", "t", "c9") == "odd"


#: The case table the browser's ``coerceLayout`` runs too (``plane/layout/cases.test.ts``).
CASES = Path(__file__).parents[2] / "pkgs/ts/nuspace-ui/src/plane/layout/cases.json"


@pytest.mark.parametrize("case", json.loads(CASES.read_text()), ids=lambda c: c["name"])
def test_the_shared_cases_reconcile_as_the_browser_does(case):
    assert reconcile(case["raw"], case["cells"]) == case["want"]


# --- get and set -------------------------------------------------------------------------


async def test_get_reconciles_and_writes_only_when_it_changed(store):
    await plane(store, "p1", "c1", "c2")
    assert await stored(store) is None
    # First read: every cell its own row in body, healed into the slot, every area there.
    assert await get(store) == body(cell("c1"), cell("c2"))
    assert await stored(store) == body(cell("c1"), cell("c2"))
    # In step: no write. The slot holds the same rows with their keys the other way
    # round, equal as values; a write would put the reconcile's key order back.
    turned = {**areas(), "body": [{"cell": "c1", "kind": "cell"}, {"cell": "c2", "kind": "cell"}]}
    await do(store, Web.views["p1"].layout.set(turned))
    assert await get(store) == body(cell("c1"), cell("c2"))
    assert [list(r) for r in (await stored(store))["body"]] == [["cell", "kind"], ["cell", "kind"]]
    # A cell made with the core op lands last in body on the next get, one removed goes.
    await do(store, fixed.cell("p1", "x = 1", id="c3", before="c1", fabrics=[]))
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("c1")))
    assert await get(store) == body(cell("c2"), cell("c3"))
    assert await stored(store) == body(cell("c2"), cell("c3"))


async def test_get_heals_a_plane_with_no_view_and_writes_nothing_for_none(store):
    await plane(store, "bare", "b1")
    assert not await store.read(Web.views.contains("bare"))
    assert await get(store, "bare") == body(cell("b1"))
    assert await stored(store, "bare") == body(cell("b1"))
    assert await get(store, "nope") == areas()
    assert not await store.read(Web.views.contains("nope"))
    # A plane with no cells and no slot reads every area empty, and writes nothing.
    await plane(store, "empty")
    assert await get(store, "empty") == areas()
    assert await stored(store, "empty") is None


async def test_an_older_list_layout_reads_as_body_and_heals_to_areas(store):
    await plane(store, "p1", "c1", "c2", "c3")
    rows = [strip(["c2"], ["c1"]), cell("c3")]
    # Written as the slot was typed before areas: a list of rows.
    old = Web.views["p1"].layout.to(nustd.kv.PrimitiveListRef.slot())
    await do(store, old.set(rows))
    assert await stored(store) == rows
    assert await get(store) == body(*rows)
    assert await stored(store) == body(*rows)
    # A set over an older slot, never read since, writes the areas too.
    await plane(store, "p2", "d1", "d2")
    await do(store, Web.views["p2"].layout.to(nustd.kv.PrimitiveListRef.slot()).set([cell("d2")]))
    await do(store, L.set("p2", {"left": [cell("d2")]}))
    assert await stored(store, "p2") == areas(left=[cell("d2")], body=[cell("d1")])


async def test_set_writes_the_layout_reconciled(store):
    await plane(store, "p1", "c1", "c2", "c3")
    held = areas(top=[strip(["c3"], ["c1"], shares=[0.4, 0.6])], right=[cell("c2")])
    await do(store, L.set("p1", held))
    assert await stored(store) == held
    # Areas left out are empty; a move between areas is one write.
    await do(store, L.set("p1", {"bottom": [cell("c1")], "body": [cell("c3"), cell("c2")]}))
    assert await stored(store) == areas(body=[cell("c3"), cell("c2")], bottom=[cell("c1")])
    # Stale: a cell gone since, a cell twice, a cell left out, a one cell strip.
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("c3")))
    stale = {"top": [strip(["c3"], ["c1"])], "body": [cell("c1"), strip(["c9"])]}
    await do(store, L.set("p1", stale))
    assert await stored(store) == areas(top=[cell("c1")], body=[cell("c2")])


async def test_set_takes_a_plain_list_as_body(store):
    await plane(store, "p1", "c1", "c2", "c3")
    rows = [strip(["c3"], ["c1"], shares=[0.4, 0.6]), cell("c2")]
    await do(store, L.set("p1", rows))
    assert await stored(store) == body(*rows)


async def test_set_refuses_what_it_cannot_do(store):
    await plane(store, "p1", "c1")
    refusals = [
        (L.set("nope", []), Missing, "nope"),
        (L.set("c1", []), Refused, "is not a plane"),
        (L.set("p1", [{"kind": "x"}]), Refused, "row 0 kind"),
        (L.set("p1", [strip(["c1"], ["c2"], shares=[0.9, 0.9])]), Refused, "shares"),
        (L.set("p1", {"middle": []}), Refused, "layout has areas"),
        (L.set("p1", {"left": [strip(["c1"], ["c2"])]}), Refused, "a rail holds cell rows only"),
        (L.set("p1", {"body": [{"kind": "x"}]}), Refused, "body row 0 kind"),
    ]
    for term, exc, said in refusals:
        with pytest.raises(exc, match=said):
            await do(store, term)
    assert await stored(store) is None
    assert not await store.read(Web.views.contains("c1"))
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("p1")))
    with pytest.raises(Removed):
        await do(store, L.set("p1", []))


async def test_set_view_with_a_layout_writes_it_as_set_does(store):
    await plane(store, "p1", "c1", "c2")
    await do(store, web.set_view("p1", layout=[strip(["c2"], ["c1"]), cell("c9")]))
    assert await stored(store) == body(strip(["c2"], ["c1"]))
    with pytest.raises(Refused, match="row 0"):
        await do(store, web.set_view("p1", layout=[{"kind": "x"}]))
    assert await stored(store) == body(strip(["c2"], ["c1"]))
    await do(store, web.set_view("p1", layout={"left": [cell("c1")], "body": [cell("c2")]}))
    assert await stored(store) == areas(left=[cell("c1")], body=[cell("c2")])


# --- The drop: cell.transfer, then the target's layout -----------------------------------


async def test_transfer_brings_the_cell_then_sets_the_targets_layout(store):
    await plane(store, "p1", "c1", "c2")
    await plane(store, "p2", "d1", "d2")
    # Beside a cell on the target: a strip made there in the same drop.
    held = body(strip(["d1"], ["c1"]), cell("d2"))
    await store.run(_transfer(Cell.from_entry("p1", "c1"), "p2", held))
    assert await store.read(parent_of("c1")) == "p2"
    assert await stored(store, "p2") == held
    # The old plane heals on its next get.
    assert await get(store, "p1") == body(cell("c2"))
    # Into the target's rail.
    held = areas(body=[strip(["d1"], ["c1"]), cell("d2")], left=[cell("c2")])
    await store.run(_transfer(Cell.from_entry("p1", "c2"), "p2", held))
    assert await get(store, "p2") == held
    assert await get(store, "p1") == areas()


async def test_a_failed_transfer_writes_nothing_and_a_failed_set_keeps_the_transfer(store):
    await plane(store, "p1", "c1", "c2")
    await plane(store, "p2", "d1")
    await plane(store, "sys", system=True)
    with pytest.raises(Refused):
        await store.run(_transfer(Cell.from_entry("p1", "c1"), "sys", body(cell("c1"))))
    assert await store.read(parent_of("c1")) == "p1"
    with pytest.raises(Refused, match="body row 0"):
        await store.run(_transfer(Cell.from_entry("p1", "c1"), "p2", {"body": [{"kind": "x"}]}))
    assert await store.read(parent_of("c1")) == "p2"
    assert await get(store, "p2") == body(cell("d1"), cell("c1"))


# --- The pane, one tab -------------------------------------------------------------------


class FakeSession(_FakeSession):
    """The shared fake session, its panes named by their plane (pane ``x<plane>``)."""

    def pane(self, plane: str, op: str) -> list[dict]:
        """The writes of ``op`` on the pane on ``plane``."""
        return super().pane(f"x{plane}", op)

    def cells(self, plane: str) -> list[dict]:
        """The cells the pane on ``plane`` draws."""
        return super().cells(f"x{plane}")

    def toasts(self) -> list[dict]:
        return [p for p in self._on_toast() if p.get("op") == "show"]

    def created(self) -> list[dict]:
        """What creates this tab sent made: ``{op, token, id, name}``, oldest first."""
        return [p for p in self._on_toast() if p.get("op") == "created"]

    def _on_toast(self) -> list[dict]:
        return [f.payload for f in self.frames if f.ref == ("toast",) and f.payload]


#: A tab compiles its whole term before the first frame: slow on a loaded machine.
BOOT_TIMEOUT = 30.0


#: How long a pane is left to settle before its ships are counted.
SETTLE = 0.3

#: Where the panes on p1 and p2 hear their events: panes ``xp1`` and ``xp2``.
P1 = ("viewer", "panes", "xp1", "ops")
P2 = ("viewer", "panes", "xp2", "ops")


async def _until(check, timeout: float = 3.0) -> None:
    deadline = asyncio.get_running_loop().time() + timeout
    while not check():
        assert asyncio.get_running_loop().time() < deadline, "timed out"
        await asyncio.sleep(0.01)


def _tab(store, sid):
    from nuspace.web.server.device import connection

    session = FakeSession()
    ctx = store.ctx.bind(Session, session)
    task = asyncio.create_task(nu.arun(scan(["testing"]) >> connection(nu.Str(sid)), ctx))
    return session, task


async def test_the_pane_ships_its_layout_with_its_order_and_hears_the_layout_events(store):
    await plane(store, "p1", "c1", "c2", "c3")
    await plane(store, "p2", "d1")
    session, task = _tab(store, "s1")

    def ships(plane: str = "p1") -> int:
        return len(session.pane(plane, "set_order"))

    def last(plane: str = "p1") -> dict:
        return session.pane(plane, "set_order")[-1]

    def view(plane: str = "p1") -> list:
        return shown(last(plane)["layout"]["body"])

    def drawn(plane: str = "p1") -> dict:
        """Every area as shipped, each as the eye sees it."""
        return {a: shown(rows) for a, rows in last(plane)["layout"].items()}

    async def settled() -> int:
        await asyncio.sleep(SETTLE)
        return ships()

    try:
        await _until(lambda: session.frames, BOOT_TIMEOUT)
        panes = {"xp1": "p1", "xp2": "p2"}
        session.notify(
            ("viewer", "ops", "planes.open"),
            {"pane_ids": list(panes), "planes": panes, "params": {}},
        )
        await _until(lambda: session.cells("p1") and session.cells("p2"))
        # The order and the layout in one write; the open healed the slot.
        assert [c["id"] for c in last()["cells"]] == ["c1", "c2", "c3"]
        assert view() == ["c1", "c2", "c3"]
        # Every area shipped, all five keys.
        assert sorted(last()["layout"]) == sorted(AREAS)
        assert await stored(store) == body(cell("c1"), cell("c2"), cell("c3"))
        heads = len(session.pane("p1", "set_head"))
        # The heal's own write wakes the order once, which finds nothing new: one ship, no loop.
        shipped = await settled()
        assert shipped == 1
        assert await settled() == shipped

        # layout.set: one write, one reship, its get finds nothing to heal.
        session.notify((*P1, "layout.set"), {"layout": body(cell("c3"), strip(["c1"], ["c2"]))})
        await _until(lambda: view() == ["c3", [["c1"], ["c2"]]])
        assert await settled() == shipped + 1
        # A layout write never reships the head.
        assert len(session.pane("p1", "set_head")) == heads
        assert await store.read(nuspace.plane.children("p1")) == ["c1", "c2", "c3"]
        # Stale rows are reconciled: c9 is no cell, c3 left out goes last.
        session.notify((*P1, "layout.set"), {"layout": {"body": [strip(["c1"], ["c2", "c9"])]}})
        await _until(lambda: view() == [[["c1"], ["c2"]], "c3"])
        # A move between areas: one write, one reship.
        shipped = await settled()
        session.notify(
            (*P1, "layout.set"),
            {"layout": {"top": [cell("c3")], "body": [strip(["c1"], ["c2"])]}},
        )
        await _until(lambda: drawn()["top"] == ["c3"])
        assert await settled() == shipped + 1
        session.notify((*P1, "layout.set"), {"layout": body(strip(["c1"], ["c2"]), cell("c3"))})
        await _until(lambda: view() == [[["c1"], ["c2"]], "c3"] and drawn()["top"] == [])
        shipped = await settled()

        # A core cell add: the stamp wakes the order, get heals (the cell last), one ship.
        await do(store, fixed.cell("p1", "x = 1", id="c4", fabrics=[]))
        await _until(lambda: view() == [[["c1"], ["c2"]], "c3", "c4"])
        assert await settled() == shipped + 1
        shipped = await settled()
        assert await settled() == shipped
        # A removed cell goes, by the strip rules.
        await do(store, nuspace.cell.remove(nuspace.Cell.from_id("c2")))
        await _until(lambda: view() == ["c1", "c3", "c4"])

        # cell.create: the browser's token where the cell goes in its layout, under c1 in a column.
        held = body(strip(["c1", "t1"], ["c3"]), cell("c4"))
        session.notify((*P1, "cell.create"), {"token": "t1", "name": "", "layout": held})
        await _until(lambda: len(session.created()) == 1)
        made = session.created()[-1]
        c5 = made["id"]
        assert (made["token"], made["name"]) == ("t1", c5)
        await _until(lambda: view() == [[["c1", c5], ["c3"]], "c4"])
        # In a rail: the token read as the id there too.
        held = areas(body=[strip(["c1", c5], ["c3"]), cell("c4")], right=[cell("t2")])
        session.notify((*P1, "cell.create"), {"token": "t2", "name": "", "layout": held})
        await _until(lambda: len(session.created()) == 2)
        c6 = session.created()[-1]["id"]
        await _until(lambda: drawn()["right"] == [c6])
        await do(store, nuspace.cell.remove(nuspace.Cell.from_id(c6)))
        await _until(lambda: drawn()["right"] == [])

        # layout.transfer: to the other pane, beside its cell, a strip made there.
        session.notify(
            (*P1, "layout.transfer"),
            {"cell_id": "c4", "plane_id": "p2", "layout": body(strip(["c4"], ["d1"]))},
        )
        await _until(lambda: view("p2") == [[["c4"], ["d1"]]] and "c4" not in view())
        assert view() == [[["c1", c5], ["c3"]]]

        # Refusals toast, the arm keeps listening.
        toasts = len(session.toasts())
        refused = [
            ("layout.set", {"layout": {"body": [{"kind": "x"}]}}, "Refused"),
            ("layout.set", {"layout": {"left": [strip(["c1"], ["c3"])]}}, "Refused"),
            ("layout.set", {}, "ValueError"),
            ("layout.set", {"rows": [cell("c3")]}, "ValueError"),
            ("layout.transfer", {"cell_id": "c1", "plane_id": "nope", "layout": {}}, "Missing"),
            ("layout.transfer", {"cell_id": "c1", "plane_id": "p2"}, "ValueError"),
            ("cell.create", {"token": "t2", "name": ""}, "ValueError"),
        ]
        for n, (op, payload, kind) in enumerate(refused, start=toasts + 1):
            session.notify((*P1, op), payload)
            await _until(lambda n=n: len(session.toasts()) == n)
            assert session.toasts()[-1]["type"] == kind, (op, session.toasts()[-1])
        # The malformed create and transfer wrote nothing.
        assert len(session.created()) == 2
        assert await store.read(parent_of("c1")) == "p1"
        session.notify((*P1, "layout.set"), {"layout": body(cell("c3"))})
        await _until(lambda: view() == ["c3", "c1", c5])
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
