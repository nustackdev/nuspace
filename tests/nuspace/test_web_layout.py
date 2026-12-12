"""``nuspace.web.ops.layout``: the rows' shape and the reconcile, ``get`` / ``set``.

The ops are bare terms, run here inside ``nuspace.atomic`` as a caller
would.
"""

from __future__ import annotations

import copy

import pytest
from _support import fixed
from _support.made import MADE

import nu
import nuspace
import nuspace.web as web
from nuspace.errors import Missing, Refused, Removed
from nuspace.shapes import ROOT
from nuspace.web.ops.layout.model import reconcile, rows_problem
from nuspace.web.shapes import Web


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


async def get(store, pid: str = "p1") -> list[dict]:
    """The layout through ``get``, in its own commit: it may heal the slot."""
    return await store.made(nuspace.atomic(L.get(pid, into=MADE)))


async def stored(store, pid: str = "p1") -> list | None:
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


def test_an_empty_layout_is_every_cell_its_own_row():
    assert reconcile([], ["c1", "c2", "c3"]) == [cell("c1"), cell("c2"), cell("c3")]
    assert reconcile(None, ["c1"]) == [cell("c1")]
    assert reconcile([], []) == []


def test_a_layout_in_step_with_the_cells_reads_back_as_it_is():
    rows = [strip(["c1", "c3"], ["c2"], shares=[0.3, 0.7]), cell("c4")]
    assert reconcile(rows, ["c4", "c3", "c2", "c1"]) == rows


def test_cells_no_longer_on_the_plane_go_by_the_strip_rules():
    rows = [cell("c1"), strip(["c2", "c3"], ["c4"], shares=[0.6, 0.4]), strip(["c5"], ["c6"])]
    # c1 removed: its row goes.
    assert shown(reconcile(rows, ["c2", "c3", "c4", "c5", "c6"])) == [
        [["c2", "c3"], ["c4"]],
        [["c5"], ["c6"]],
    ]
    # c4 out: its column goes, the share left rescales to 1.
    got = reconcile(rows, ["c1", "c2", "c3", "c5", "c6"])
    assert got[1] == strip(["c2", "c3"], shares=[1.0])
    # c2 and c3 out: the strip left with c4 alone is a cell row.
    assert reconcile(rows, ["c1", "c4", "c5", "c6"])[1] == cell("c4")
    # Every cell of a strip out: the strip goes.
    assert shown(reconcile(rows, ["c1", "c5", "c6"])) == ["c1", [["c5"], ["c6"]]]
    # A three column strip losing one: the two left keep their ratio.
    three = [strip(["a"], ["b"], ["c"], shares=[0.2, 0.2, 0.6])]
    shares = [c["share"] for c in reconcile(three, ["a", "c"])[0]["columns"]]
    assert shares == pytest.approx([0.25, 0.75])


def test_a_cell_in_two_places_stays_with_its_first_holder():
    rows = [strip(["c1"], ["c2"]), cell("c1"), strip(["c2", "c3"], ["c4"])]
    assert shown(reconcile(rows, ["c1", "c2", "c3", "c4"])) == [
        [["c1"], ["c2"]],
        [["c3"], ["c4"]],
    ]
    # Twice inside one strip.
    assert reconcile([strip(["c1", "c1"], ["c2"])], ["c1", "c2"]) == [strip(["c1"], ["c2"])]


def test_new_cells_go_last_in_cells_order():
    rows = [strip(["c1"], ["c2"])]
    assert shown(reconcile(rows, ["c3", "c1", "c4", "c2"])) == [[["c1"], ["c2"]], "c3", "c4"]


def test_a_row_off_the_shape_is_dropped_and_its_cells_go_last():
    rows = [{"kind": "x"}, cell("c2"), {"kind": "cell", "cell": "c1", "id": "x"}]
    assert reconcile(rows, ["c1", "c2"]) == [cell("c2"), cell("c1")]


def test_reconcile_is_pure():
    """New values only, inputs untouched, the same input the same output."""
    rows = [strip(["a", "gone"], ["b"], shares=[0.5, 0.5]), cell("a"), strip(["c"])]
    cells = ["c", "b", "a", "d"]
    frozen = copy.deepcopy(rows), list(cells)
    first = reconcile(rows, cells)
    for _ in range(3):
        assert reconcile(rows, cells) == first
    assert (rows, cells) == frozen
    # Nothing in the answer is a piece of the input: changing it changes nothing given.
    kept = reconcile([strip(["a"], ["b"])], ["a", "b"])
    given = [strip(["a"], ["b"])]
    out = reconcile(given, ["a", "b"])
    out[0]["columns"][0]["cells"].append("z")
    assert given == kept


# --- get and set -------------------------------------------------------------------------


async def test_get_reconciles_and_writes_only_when_it_changed(store):
    await plane(store, "p1", "c1", "c2")
    assert await stored(store) is None
    # First read: every cell its own row, healed into the slot.
    assert await get(store) == [cell("c1"), cell("c2")]
    assert await stored(store) == [cell("c1"), cell("c2")]
    # In step: no write. The slot holds the same rows with their keys the other way
    # round, equal as values; a write would put the reconcile's key order back.
    turned = [{"cell": "c1", "kind": "cell"}, {"cell": "c2", "kind": "cell"}]
    await do(store, Web.views["p1"].layout.set(turned))
    assert await get(store) == [cell("c1"), cell("c2")]
    assert [list(r) for r in await stored(store)] == [["cell", "kind"], ["cell", "kind"]]
    # A cell made with the core op lands last on the next get, one removed goes.
    await do(store, fixed.cell("p1", "x = 1", id="c3", before="c1", fabrics=[]))
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("c1")))
    assert await get(store) == [cell("c2"), cell("c3")]
    assert await stored(store) == [cell("c2"), cell("c3")]


async def test_get_heals_a_plane_with_no_view_and_writes_nothing_for_none(store):
    await plane(store, "bare", "b1")
    assert not await store.read(Web.views.contains("bare"))
    assert await get(store, "bare") == [cell("b1")]
    assert await stored(store, "bare") == [cell("b1")]
    assert await get(store, "nope") == []
    assert not await store.read(Web.views.contains("nope"))


async def test_set_writes_the_rows_reconciled(store):
    await plane(store, "p1", "c1", "c2", "c3")
    rows = [strip(["c3"], ["c1"], shares=[0.4, 0.6]), cell("c2")]
    await do(store, L.set("p1", rows))
    assert await stored(store) == rows
    # Stale rows: a cell gone since, a cell twice, a cell left out, a one cell strip.
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("c3")))
    stale = [strip(["c3"], ["c1"]), cell("c1"), strip(["c9"])]
    await do(store, L.set("p1", stale))
    assert await stored(store) == [cell("c1"), cell("c2")]


async def test_set_refuses_what_it_cannot_do(store):
    await plane(store, "p1", "c1")
    refusals = [
        (L.set("nope", []), Missing, "nope"),
        (L.set("c1", []), Refused, "is not a plane"),
        (L.set("p1", [{"kind": "x"}]), Refused, "row 0 kind"),
        (L.set("p1", [strip(["c1"], ["c2"], shares=[0.9, 0.9])]), Refused, "shares"),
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
    assert await stored(store) == [strip(["c2"], ["c1"])]
    with pytest.raises(Refused, match="row 0"):
        await do(store, web.set_view("p1", layout=[{"kind": "x"}]))
    assert await stored(store) == [strip(["c2"], ["c1"])]
