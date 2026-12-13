"""``nuspace.web.refs.plane``: the PlaneRef protocol and the Layout rows' shape.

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
from nuspace.web.refs.plane import PlaneRef, here, plane_ref, rows_problem
from nuspace.web.refs.shell import Shell
from nustd.ui.core.session import Session


#: The run of plane ``p1`` in slot ``left`` of tab ``tab-7``, as nav adds it.
ENV = {"web": {"sid": "tab-7", "slot": "left", "plane": "p1"}}
CHAIN = [ROOT, "p1"]

#: Where its PlaneRef sits.
AT = ("shell", "ui", "left", "p1")

#: The mixins, in the class line's order.
MIXINS = (plane.List, plane.Layout, plane.Edit, plane.Scrollbar, plane.Screen)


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
    held = nu.let(Here, term, cell=CHAIN, run="", env=env)
    await nu.arun(held, nu.Context().bind(Session, tab))
    return tab


def frames(tab: Tab) -> list[tuple[str, tuple[str, ...], object]]:
    return [(f.op, tuple(f.ref), f.payload) for f in tab.frames]


# --- The ref ----------------------------------------------------------------------------


def test_one_class_carries_every_mixin_on_a_mounted_leaf_of_wire_type_plane():
    assert PlaneRef._wire_type == "Plane"
    assert all(issubclass(PlaneRef, m) for m in (*MIXINS, plane.PlaneBase, MountedRef))
    with pytest.raises(TypeError, match="leaf"):
        nustd.ui.TextRef("t", parent_ref=plane_ref(Shell.shell, "left", "p1"))


def test_no_two_mixins_name_one_thing_and_none_shadows_a_ref():
    """The first definition wins silently, so a name defined twice would lose one side."""
    owned = [{n for n in vars(m) if not n.startswith("_")} for m in (*MIXINS, plane.PlaneBase)]
    seen: set[str] = set()
    for names in owned:
        assert not names & seen
        seen |= names
    assert not seen & {n for n in dir(MountedRef) if not n.startswith("_")}


def test_the_protocol_names_match_the_browsers():
    assert plane.PROTOCOL == 1
    assert plane.CAPS == ("list", "layout", "edit", "scrollbar", "screen")
    assert plane.EVENTS == ("prop", "layout", "near_start", "near_end", "add", "scroll", "size")
    assert plane.KEPT == ("width", "frame", "editable")


async def test_here_is_the_running_plane_in_the_slot_its_run_draws_in():
    """Read where the prog runs: one built prog draws in whichever slot runs it."""
    prog = here().set_caps(["layout", "edit"])
    for slot in ("left", "right"):
        env = {"web": {**ENV["web"], "slot": slot}}
        tab = await drawn(prog, env=env)
        ((op, ref, payload),) = frames(tab)
        assert (op, ref) == ("write", ("shell", "ui", slot, "p1"))
        assert payload == {"protocol": 1, "caps": ["layout", "edit"]}
        assert [step[1] for step in tab.frames[0].chain][-1] == "Plane"


async def test_here_outside_a_run_raises():
    with pytest.raises(LookupError):
        await nu.arun(here().set_caps([]), nu.Context().bind(Session, Tab()))


# --- Props ------------------------------------------------------------------------------


async def test_each_prop_is_a_write_by_key():
    ref = here()
    rows = [{"kind": "cell", "cell": "c1"}]
    tab = await drawn(
        ref.set_width("board")
        >> ref.set_frame("bare")
        >> ref.set_editable(False)
        >> ref.set_cells(["c1", "c2"])
        >> ref.set_layout(rows)
        >> ref.set_more(True, False)
        >> ref.set_props({"width": "full", "editable": True})
    )
    assert frames(tab) == [
        ("write", AT, {"width": "board"}),
        ("write", AT, {"frame": "bare"}),
        ("write", AT, {"editable": False}),
        ("write", AT, {"cells": ["c1", "c2"]}),
        ("write", AT, {"layout": rows}),
        ("write", AT, {"more_before": True, "more_after": False}),
        ("write", AT, {"width": "full", "editable": True}),
    ]


@pytest.mark.parametrize(
    ("bad", "said"),
    [
        (lambda r: r.set_width("wide"), "a width is doc, board, full, not wide"),
        (lambda r: r.set_frame("thin"), "a frame is full, bare, not thin"),
    ],
)
async def test_a_width_or_frame_off_its_list_raises_when_it_runs_and_sends_nothing(bad, said):
    tab = Tab()
    with pytest.raises(ValueError, match=said):
        await drawn(bad(here()), tab=tab)
    assert tab.frames == []


# --- Commands ---------------------------------------------------------------------------


async def test_commands_ship_as_their_own_ops():
    ref = here()
    tab = await drawn(
        ref.to_top()
        >> ref.to_bottom(smooth=True)
        >> ref.to_cell("c3")
        >> ref.follow(plane.FOLLOW_BOTTOM)
        >> ref.created("t1", "c9", "Notes")
    )
    got = frames(tab)
    assert [op for op, _, _ in got] == ["scroll_to"] * 3 + ["follow", "created"]
    assert {ref for _, ref, _ in got} == {AT}
    scrolls = [p for op, _, p in got if op == "scroll_to"]
    assert [(p["to"], p["cell"], p["smooth"]) for p in scrolls] == [
        ("top", "", False),
        ("bottom", "", True),
        ("cell", "c3", False),
    ]
    # Each command its own seq: the same scroll sent twice scrolls twice.
    assert len({p["seq"] for p in scrolls}) == 3
    assert got[3][2] == {"mode": "bottom"}
    assert got[4][2] == {"token": "t1", "id": "c9", "name": "Notes"}


# --- State ------------------------------------------------------------------------------


async def test_state_is_a_round_trip_read_of_what_the_browser_kept():
    ref = here()
    tab = Tab(scroll={"top": 10, "height": 400, "max": 900}, size={"w": 800, "h": 600})
    got = await nu.arun(
        nu.let(Here, nu.List.of(ref.current(), ref.size()), cell=CHAIN, run="", env=ENV),
        nu.Context().bind(Session, tab),
    )
    assert got[0] == [{"top": 10, "height": 400, "max": 900}, {"w": 800, "h": 600}]
    assert tab.asked == [(AT, "scroll"), (AT, "size")]


# --- Events -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("hear", "event", "fields"),
    [
        (lambda r: r.on_prop(), "prop", {"name": "width", "value": "full"}),
        (lambda r: r.on_layout(), "layout", {"layout": [{"kind": "cell", "cell": "c1"}]}),
        (lambda r: r.on_near_start(), "near_start", {}),
        (lambda r: r.on_near_end(), "near_end", {}),
        (lambda r: r.on_add(), "add", {"token": "t1", "at": []}),
        (lambda r: r.on_scroll(), "scroll", {"top": 0, "height": 10, "max": 20}),
        (lambda r: r.on_size_change(), "size", {"w": 1, "h": 2}),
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
    held = nu.let(Here, listening, cell=CHAIN, run="", env=ENV)
    task = asyncio.create_task(nu.arun(held, nu.Context().bind(Session, tab)))
    try:
        # The session counts the prog's listeners: what it tells the browser to send.
        for _ in range(200):
            if tab._watching:
                break
            await asyncio.sleep(0.01)
        assert list(tab._watching) == [(AT, event)]
        other = "size" if event != "size" else "scroll"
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
