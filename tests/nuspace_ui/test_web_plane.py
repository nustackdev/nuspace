"""``nuspace.web.refs.plane``: the PlaneRef protocol 2, its facets, and the Layout rows' shape.

The protocol is checked over a session with no socket: what each prop
write, command and read puts on the wire, at the path ``here()`` names,
and which events a prog hears. The rows' shape check is plain python.
"""

from __future__ import annotations

import asyncio

import pytest
from _support.session import FakeSession

import nu
import nustd.kv
import nustd.ui
from nu.lang import ScalarAction
from nuspace.kernel.here import Here
from nuspace.shapes import ROOT
from nuspace.web.refs import plane
from nuspace.web.refs._base import MountedRef
from nuspace.web.refs.plane import PlaneRef, here, plane_ref, rows_problem, viewport
from nuspace.web.refs.shell import Shell
from nustd.ui.core.session import Session


#: The run of plane ``p1`` in slot ``left`` of tab ``tab-7``, as nav adds it.
ENV = {"web": {"sid": "tab-7", "slot": "left", "plane": "p1"}}
CHAIN = [ROOT, "p1"]

#: The run drawing.
RUN = "r1"

#: Where its PlaneRef sits: under its slot's run.
AT = ("shell", "ui", "left", RUN, "p1")

#: The facets, one per category.
FACETS = (plane.Arrangement, plane.Membership, plane.Viewport, plane.View)


class Tab(FakeSession):
    """A tab with no socket whose reads answer from ``kept``, by ``(path, field)``."""

    def __init__(self, **kept: object) -> None:
        super().__init__()
        self.kept = kept
        self.asked: list[tuple[tuple[str, ...], str | None]] = []

    async def aread(self, path: tuple[str, ...], field: str | None = None) -> object:
        self.asked.append((tuple(path), field))
        return self.kept.get(field or "")


async def drawn(term: nu.Nu, *, env: dict = ENV, tab: Tab | None = None) -> Tab:
    """``term`` run as plane ``p1``'s prog in ``env``, on ``tab``. The tab, with what went out."""
    tab = tab or Tab()
    held = nu.let(Here, term, cell=CHAIN, run=RUN, env=env)
    await nu.arun(held, nu.Context().bind(Session, tab))
    return tab


def frames(tab: Tab) -> list[tuple[str, tuple[str, ...], object]]:
    return [(f.op, tuple(f.ref), f.payload) for f in tab.frames]


# --- The ref ----------------------------------------------------------------------------


def test_one_mounted_leaf_of_wire_type_plane_with_a_facet_per_category():
    assert PlaneRef._wire_type == "Plane"
    assert issubclass(PlaneRef, MountedRef)
    ref = plane_ref(Shell.shell, "left", RUN, "p1")
    got = (ref.arrangement, ref.membership, ref.viewport, ref.view)
    assert tuple(type(f) for f in got) == FACETS
    with pytest.raises(TypeError, match="leaf"):
        nustd.ui.TextRef("t", parent_ref=ref)


def test_no_facet_shadows_a_ref_name():
    assert not {"arrangement", "membership", "viewport", "view"} & set(dir(MountedRef))


def test_every_wire_name_is_its_category_dot_member_and_none_repeats():
    groups = {
        "arrangement": plane.ARRANGEMENT,
        "membership": plane.MEMBERSHIP,
        "viewport": plane.VIEWPORT,
        "view": plane.VIEW,
    }
    seen: list[str] = []
    for category, names in groups.items():
        assert all(n.startswith(f"{category}.") for n in names)
        seen += names
    assert len(seen) == len(set(seen))
    assert plane.PROTOCOL == 3


async def test_here_is_the_running_plane_in_the_slot_its_run_draws_in():
    """Read where the prog runs: one built prog draws in whichever slot runs it."""
    prog = here().paint_protocol()
    for slot in ("left", "right"):
        env = {"web": {**ENV["web"], "slot": slot}}
        tab = await drawn(prog, env=env)
        ((op, ref, payload),) = frames(tab)
        assert (op, ref) == ("write", ("shell", "ui", slot, RUN, "p1"))
        assert payload == {"protocol": 3}
        assert [step[1] for step in tab.frames[0].chain][-1] == "Plane"


async def test_here_outside_a_run_raises():
    with pytest.raises(LookupError):
        await nu.arun(here().paint_protocol(), nu.Context().bind(Session, Tab()))


# --- Props ------------------------------------------------------------------------------


async def test_each_prop_is_a_write_by_whole_key():
    ref = here()
    rows = [{"kind": "cell", "cell": "c1"}]
    tab = await drawn(
        ref.arrangement.enable("layout", True)
        >> ref.arrangement.set_enabled(False)
        >> ref.arrangement.show_rows(rows)
        >> ref.membership.enable(True, False)
        >> ref.membership.set_add(False)
        >> ref.membership.set_remove(True)
        >> ref.viewport.enable(True, False)
        >> ref.view.set("board", "bare", False)
    )
    assert frames(tab) == [
        (
            "write",
            AT,
            {
                "arrangement.kind": "layout",
                "arrangement.enabled": True,
                "arrangement.lazy.enabled": False,
            },
        ),
        ("write", AT, {"arrangement.enabled": False}),
        ("write", AT, {"arrangement.rows": rows}),
        ("write", AT, {"membership.add.enabled": True, "membership.remove.enabled": False}),
        ("write", AT, {"membership.add.enabled": False}),
        ("write", AT, {"membership.remove.enabled": True}),
        (
            "write",
            AT,
            {
                "viewport.scroll.enabled": True,
                "viewport.screen.enabled": False,
                "viewport.virtualize.enabled": False,
            },
        ),
        ("write", AT, {"view.width": "board", "view.frame": "bare", "view.gutter": False}),
    ]


async def test_lazy_and_virtualize_go_out_with_their_category_when_on():
    ref = here()
    tab = await drawn(
        ref.arrangement.enable("list", True, lazy=True)
        >> ref.viewport.enable(False, True, virtualize=True)
    )
    assert frames(tab) == [
        (
            "write",
            AT,
            {
                "arrangement.kind": "list",
                "arrangement.enabled": True,
                "arrangement.lazy.enabled": True,
            },
        ),
        (
            "write",
            AT,
            {
                "viewport.scroll.enabled": False,
                "viewport.screen.enabled": True,
                "viewport.virtualize.enabled": True,
            },
        ),
    ]


@pytest.mark.parametrize(
    ("bad", "said"),
    [
        (lambda r: r.arrangement.enable("grid", True), "a kind is list, layout, not grid"),
        (lambda r: r.view.set("wide", "full", True), "a width is doc, board, full, not wide"),
        (lambda r: r.view.set("doc", "thin", True), "a frame is full, bare, not thin"),
        (lambda r: r.viewport.follow("top"), "a follow mode is bottom, none, not top"),
        (lambda r: r.viewport.scroll_to("left"), "a scroll target is top, bottom, cell"),
    ],
)
async def test_a_value_off_its_list_raises_when_it_runs_and_sends_nothing(bad, said):
    tab = Tab()
    with pytest.raises(ValueError, match=said):
        await drawn(bad(here()), tab=tab)
    assert tab.frames == []


# --- Commands ---------------------------------------------------------------------------


async def test_commands_ship_as_their_namespaced_ops():
    ref = here()
    tab = await drawn(
        ref.viewport.to_top()
        >> ref.viewport.to_bottom(smooth=True)
        >> ref.viewport.to_cell("c3")
        >> ref.viewport.follow(viewport.FOLLOW_BOTTOM)
        >> ref.membership.added("t1", "c9", "Notes")
    )
    got = frames(tab)
    assert [op for op, _, _ in got] == ["viewport.scroll_to"] * 3 + [
        "viewport.follow",
        "membership.added",
    ]
    assert {ref for _, ref, _ in got} == {AT}
    scrolls = [p for op, _, p in got if op == "viewport.scroll_to"]
    assert [(p["to"], p["cell"], p["smooth"]) for p in scrolls] == [
        ("top", "", False),
        ("bottom", "", True),
        ("cell", "c3", False),
    ]
    # Each command its own seq: the same scroll sent twice scrolls twice.
    assert len({p["seq"] for p in scrolls}) == 3
    assert got[3][2] == {"mode": "bottom"}
    assert got[4][2] == {"token": "t1", "id": "c9", "name": "Notes"}


async def test_list_commands_ship_insert_remove_and_clear_by_id():
    """A List ships changes, never its whole list: ids in after an anchor, ids out, all out."""
    ref = here()
    tab = await drawn(
        ref.arrangement.insert(["c1", "c2"])
        >> ref.arrangement.insert(["c3"], after="c1")
        >> ref.arrangement.remove(["c2"])
        >> ref.arrangement.clear()
    )
    assert [(op, at, p) for op, at, p in frames(tab)] == [
        ("arrangement.insert", AT, {"ids": ["c1", "c2"], "after": ""}),
        ("arrangement.insert", AT, {"ids": ["c3"], "after": "c1"}),
        ("arrangement.remove", AT, {"ids": ["c2"]}),
        ("arrangement.clear", AT, {}),
    ]


# --- Reads ------------------------------------------------------------------------------


async def test_reads_are_a_round_trip_of_what_the_browser_kept():
    ref = here()
    kept = {"viewport.scroll": {"top": 10, "height": 400, "max": 900}, "viewport.size": {"w": 8}}
    tab = Tab(**kept)
    got = await nu.arun(
        nu.let(
            Here,
            nu.List.of(ref.viewport.scroll(), ref.viewport.size()),
            cell=CHAIN,
            run=RUN,
            env=ENV,
        ),
        nu.Context().bind(Session, tab),
    )
    assert got[0] == [kept["viewport.scroll"], kept["viewport.size"]]
    assert tab.asked == [(AT, "viewport.scroll"), (AT, "viewport.size")]


# --- Requests and reports ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("hear", "event", "fields"),
    [
        (lambda r: r.arrangement.on_reorder(), "arrangement.reorder", {"rows": []}),
        (lambda r: r.arrangement.on_near_edge(), "arrangement.near_edge", {"edge": "start"}),
        (lambda r: r.membership.on_add(), "membership.add", {"token": "t1", "at": []}),
        (lambda r: r.viewport.on_scrolled(), "viewport.scrolled", {"top": 0, "max": 20}),
        (lambda r: r.viewport.on_resized(), "viewport.resized", {"w": 1, "h": 2}),
    ],
)
async def test_the_prog_hears_each_event_by_name_and_no_other(hear, event, fields):
    heard: list[object] = []
    keep = nu.host(
        lambda value, _step: heard.append(value),
        name="KeepHeard",
        base=ScalarAction,
        mutates=frozenset({0}),
    )
    tab = Tab()
    listening = nu.ReactEvery(hear(here()), lambda ev: keep(ev, 0))
    held = nu.let(Here, listening, cell=CHAIN, run=RUN, env=ENV)
    task = asyncio.create_task(nu.arun(held, nu.Context().bind(Session, tab)))
    try:
        # The session counts the prog's listeners: what it tells the browser to send.
        for _ in range(200):
            if tab._watching:
                break
            await asyncio.sleep(0.01)
        assert list(tab._watching) == [(AT, event)]
        other = "viewport.resized" if event != "viewport.resized" else "viewport.scrolled"
        tab.notify(AT, {"event": other})
        tab.notify(AT, {"event": event, **fields})
        for _ in range(200):
            if heard:
                break
            await asyncio.sleep(0.01)
        assert heard == [{"event": event, **fields}]
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


# --- The Layout rows: shape -------------------------------------------------------------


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


def test_cell_rows_and_strips_are_a_layout():
    assert rows_problem([]) == ""
    assert rows_problem([cell("c1"), strip(["c2", "c3"], ["c4"], shares=[0.7, 0.3])]) == ""
    # One cell in a strip, or a cell twice, is on the shape: the prog's to settle.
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


def test_the_host_runs_the_same_check_in_a_term():
    assert nu.run(plane.RowsProblem("nope"))[0] == "layout is not a list of rows"
    assert nu.run(plane.RowsProblem([cell("c1")]))[0] == ""
