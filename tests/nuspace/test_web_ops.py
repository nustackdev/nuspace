"""``nuspace.web``: each op's writes, its raises, and the reads a cell on a pane makes.

Every op is a bare term, run here inside ``nuspace.atomic`` as a caller
would.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

import nu
import nuspace
import nuspace.web as web
import nustd.ui
from nuspace.errors import Exists, Missing, Refused, Removed
from nuspace.places import inside
from nuspace.shapes import ROOT, Space
from nustd.ui import Session


#: Run on both backends: in memory, and the space's sqlite files.
STORES = ("memory", "sqlite")

tabs = web.Conn.connections

#: A plane's prog: it runs no cell.
PROG = "def out():\n    return nu.Noop()\n"


async def do(store, term):
    return await store.run(nuspace.atomic(term))


async def plane(store, pid, *, parent=ROOT, **kw):
    """A plane ``pid`` under ``parent``, named after its id unless told otherwise."""
    kw.setdefault("name", pid)
    await do(store, nuspace.plane.add(parent, PROG, id=pid, **kw))
    return pid


# --- Views -------------------------------------------------------------------------------


async def test_set_view_writes_the_view_row_with_its_flags(store):
    await plane(store, "p1")
    await do(store, web.set_view("p1", editable=True, width="board"))
    row = await store.read(web.Web.views["p1"].extract())
    assert row == {"editable": True, "width": "board"}


async def test_set_view_raises_for_a_missing_removed_or_cell(store):
    with pytest.raises(Missing):
        await do(store, web.set_view("nope", width="board"))
    await plane(store, "p2")
    await do(store, nuspace.cell.remove("p2"))
    with pytest.raises(Removed):
        await do(store, web.set_view("p2", width="board"))
    await plane(store, "p3")
    await do(store, nuspace.cell.add("p3", "x = 1", id="c1", fabrics=[]))
    with pytest.raises(Refused):
        await do(store, web.set_view("c1", width="board"))


async def test_set_view_changes_only_the_flags_given(store):
    await plane(store, "p1")
    await do(store, web.set_view("p1", editable=False))
    await do(store, web.set_view("p1", width="full"))
    row = await store.read(web.Web.views["p1"].extract())
    assert row == {"editable": False, "width": "full"}
    with pytest.raises(Missing):
        await do(store, web.set_view("p9", editable=True))


async def test_a_width_is_doc_board_or_full(store):
    await plane(store, "p1")
    with pytest.raises(Refused):
        await do(store, web.set_view("p1", width="wide"))
    assert await store.read(web.view("p1")) == {"editable": True, "width": "doc"}
    await do(store, web.set_view("p1", width="board"))
    with pytest.raises(Refused):
        await do(store, web.set_view("p1", width="wide"))
    assert await store.read(web.Web.views["p1"].width) == "board"


async def test_view_defaults_editable_off_for_a_system_plane(store):
    await plane(store, "sys", system=True)
    assert await store.read(web.view("sys")) == {"editable": False, "width": "doc"}
    assert await store.read(web.view("ghost")) == {"editable": True, "width": "doc"}


# --- Recents ------------------------------------------------------------------------------


async def test_visit_moves_to_the_front_and_caps(store):
    for i in range(web.RECENTS_CAP + 2):
        await plane(store, f"p{i}")
        await do(store, web.visit(f"p{i}"))
    await do(store, web.visit("p5"))
    recents = await store.read(nu.list(web.Web.recents))
    assert len(recents) == web.RECENTS_CAP
    assert recents[:2] == [[ROOT, "p5"], [ROOT, f"p{web.RECENTS_CAP + 1}"]]
    last = [chain[-1] for chain in recents]
    assert "p0" not in last
    assert last.count("p5") == 1


async def test_visit_keeps_the_chain_and_dedupes_by_its_last_id(store):
    await plane(store, "a")
    await plane(store, "b", parent="a")
    await do(store, web.visit("b"))
    await do(store, web.visit("a"))
    await do(store, web.visit(nuspace.at("/a/b")))
    assert await store.read(nu.list(web.Web.recents)) == [[ROOT, "a", "b"], [ROOT, "a"]]


async def test_visit_skips_system_and_dot_named_planes(store):
    await plane(store, "sys", system=True)
    await plane(store, "dot", name=".hidden")
    await do(store, web.visit("sys"))
    await do(store, web.visit("dot"))
    assert await store.read(nu.list(web.Web.recents.fallback([]))) == []


async def test_visit_raises_for_missing_removed_a_cell_or_root(store):
    with pytest.raises(Missing):
        await do(store, web.visit("nope"))
    await plane(store, "gone")
    await do(store, nuspace.cell.remove("gone"))
    with pytest.raises(Removed):
        await do(store, web.visit("gone"))
    await plane(store, "a")
    await do(store, nuspace.cell.add("a", "x = 1", id="c1", fabrics=[]))
    with pytest.raises(Refused):
        await do(store, web.visit("c1"))
    with pytest.raises((Refused, Missing)):
        await do(store, web.visit(ROOT))


# --- Tabs and panes -----------------------------------------------------------------------


async def test_open_and_close_tab(store):
    await do(store, web.open_tab("t1"))
    assert await store.read(tabs["t1"].extract()) == {"order": [], "panes": {}, "expanded": {}}
    with pytest.raises(Exists):
        await do(store, web.open_tab("t1"))
    await do(store, web.close_tab("t1"))
    assert not await store.read(tabs.contains("t1"))
    with pytest.raises(Missing):
        await do(store, web.close_tab("t1"))


async def test_set_panes_adds_new_panes_drops_closed_and_keeps_order(store):
    for p in ("a", "b", "c"):
        await plane(store, p)
    await do(store, web.open_tab("t"))
    await do(store, web.set_panes("t", ["a", "b"]))
    await do(store, web.set_pane_params("t", "a", {"row": "1"}))
    await do(store, web.set_panes("t", ["b", "a", "c"]))
    tab = await store.read(tabs["t"].extract())
    assert tab["order"] == ["b", "a", "c"]
    assert tab["panes"]["a"]["params"] == {"row": "1"}
    opened = tab["panes"]["c"].pop("opened")
    assert opened.startswith("po_")
    assert tab["panes"]["c"] == {"params": {}, "plane_run": "", "restart": ""}
    await do(store, web.set_panes("t", ["c"]))
    tab = await store.read(tabs["t"].extract())
    assert tab["order"] == ["c"]
    assert set(tab["panes"]) == {"c"}
    # A pane kept keeps its open; one closed and opened again is a new open.
    assert tab["panes"]["c"]["opened"] == opened
    await do(store, web.set_panes("t", []))
    await do(store, web.set_panes("t", ["c"]))
    assert await store.read(tabs["t"].panes["c"].opened) not in ("", opened)


async def test_set_panes_keeps_a_pane_whose_plane_was_removed_since(store):
    await plane(store, "a")
    await plane(store, "b")
    await do(store, web.open_tab("t"))
    await do(store, web.set_panes("t", ["a"]))
    await do(store, nuspace.cell.remove("a"))
    await do(store, web.set_panes("t", ["a", "b"]))
    assert await store.read(nu.list(tabs["t"].order)) == ["a", "b"]


async def test_set_panes_opens_a_plane_missing_or_with_no_view(store):
    await plane(store, "off")
    await do(store, web.open_tab("t"))
    await do(store, web.set_panes("t", ["ghost", "off"]))
    tab = await store.read(tabs["t"].extract())
    assert tab["order"] == ["ghost", "off"]
    opened = tab["panes"]["off"].pop("opened")
    assert opened.startswith("po_")
    assert tab["panes"]["off"] == {"params": {}, "plane_run": "", "restart": ""}


async def test_set_panes_raises(store):
    await plane(store, "a")
    with pytest.raises(Missing):
        await do(store, web.set_panes("nope", ["a"]))
    await do(store, web.open_tab("t"))
    with pytest.raises(Refused):
        await do(store, web.set_panes("t", ["a", "a"]))
    with pytest.raises(Refused):
        await do(store, web.set_panes("t", [""]))
    # Nothing landed: each raise aborted its commit.
    assert await store.read(tabs["t"].extract()) == {"order": [], "panes": {}, "expanded": {}}


async def test_pane_ops_raise_without_the_pane(store):
    await plane(store, "a")
    await do(store, web.open_tab("t"))
    with pytest.raises(Missing):
        await do(store, web.set_pane_params("t", "a", {}))
    with pytest.raises(Missing):
        await do(store, web.restart_pane("t", "a"))


async def test_restart_pane_writes_a_new_token_each_time(store):
    await plane(store, "a")
    await do(store, web.open_tab("t"))
    await do(store, web.set_panes("t", ["a"]))
    token = tabs["t"].panes["a"].restart
    await do(store, web.restart_pane("t", "a"))
    first = await store.read(token)
    await do(store, web.restart_pane("t", "a"))
    assert first != "" and await store.read(token) != first


# --- restart_cell: without a kernel, the run records written by hand -------------------


async def pane_on(
    store, *, run: bool = False, started: bool = False, ended: bool = False, running=("c1", "c2")
):
    """Tab ``t`` with a pane on plane ``a`` (cells ``c1``, ``c2``), its run as asked: its id, or ``""``.

    A started run has a cell run of each cell in ``running``.
    """
    await plane(store, "a")
    for c in ("c1", "c2"):
        await do(store, nuspace.cell.add("a", "x = 1", id=c, fabrics=[]))
    await do(store, web.open_tab("t"))
    await do(store, web.set_panes("t", ["a"]))
    if run:
        made = await store.made(nuspace.atomic(nuspace.plane_run.add("a", into=_made())))
        await do(store, tabs["t"].panes["a"].plane_run.set(made))
        if started:
            await do(store, nuspace.plane_run.start(made))
            for c in running:
                await do(store, nuspace.cell_run.add(made, c))
        if ended:
            await do(store, nuspace.plane_run.end(made, "ok"))
        return made
    return ""


def cell_runs(run: str, cell: str):
    node = Space.exec.indexes.history.plane_to_plane_runs["a"].runs[run]
    ids = node.cell_to_cell_runs[cell].ids
    return nu.If(ids.exists(), nu.list(ids.keys()), nu.Literal([]))


async def test_restart_cell_in_a_started_run_adds_a_cell_run(store):
    run = await pane_on(store, run=True, started=True)
    (old,) = await store.read(cell_runs(run, "c1"))
    await store.run(web.restart_cell("t", "c1"))
    old_row = await store.read(Space.exec.cell_runs[old].extract())
    assert old_row.get("interrupt_at") is not None
    first, new = await store.read(cell_runs(run, "c1"))
    assert first == old
    row = await store.read(Space.exec.cell_runs[new].extract())
    assert row["plane_run"] == run and row["by"] == "web"
    # The other cell runs on; the plane run is the same; no restart asked.
    assert len(await store.read(cell_runs(run, "c2"))) == 1
    assert await store.read(tabs["t"].panes["a"].restart) == ""


async def test_restart_cell_with_no_cell_run_yet_adds_one(store):
    run = await pane_on(store, run=True, started=True, running=("c2",))
    (other,) = await store.read(cell_runs(run, "c2"))
    await store.run(web.restart_cell("t", "c1"))
    (new,) = await store.read(cell_runs(run, "c1"))
    row = await store.read(Space.exec.cell_runs[new].extract())
    assert row["plane_run"] == run and row["by"] == "web"
    # Nothing was interrupted, no restart asked.
    assert (await store.read(Space.exec.cell_runs[other].extract())).get("interrupt_at") is None
    assert await store.read(tabs["t"].panes["a"].restart) == ""


async def test_restart_cell_in_a_run_not_started_does_nothing(store):
    run = await pane_on(store, run=True)
    await store.run(web.restart_cell("t", "c1"))
    assert await store.read(cell_runs(run, "c1")) == []
    assert await store.read(tabs["t"].panes["a"].restart) == ""


async def test_restart_cell_with_no_live_run_restarts_the_pane(store):
    await pane_on(store)
    await store.run(web.restart_cell("t", "c1"))
    token = await store.read(tabs["t"].panes["a"].restart)
    assert token != ""
    await store.run(web.restart_cell("t", "c2"))
    assert await store.read(tabs["t"].panes["a"].restart) not in ("", token)


async def test_restart_cell_on_an_ended_run_restarts_the_pane(store):
    run = await pane_on(store, run=True, started=True, ended=True)
    before = await store.read(cell_runs(run, "c1"))
    await store.run(web.restart_cell("t", "c1"))
    assert await store.read(tabs["t"].panes["a"].restart) != ""
    assert await store.read(cell_runs(run, "c1")) == before


async def test_restart_cell_raises(store):
    await pane_on(store)
    await plane(store, "b")
    await do(store, nuspace.cell.add("b", "x = 1", id="cb", fabrics=[]))
    with pytest.raises(Missing):
        await store.run(web.restart_cell("t", "ghost"))
    with pytest.raises(Missing):
        await store.run(web.restart_cell("t", "cb"))
    with pytest.raises(Missing):
        await store.run(web.restart_cell("nope", "c1"))
    await do(store, nuspace.cell.remove("c2"))
    with pytest.raises(Removed):
        await store.run(web.restart_cell("t", "c2"))
    assert await store.read(tabs["t"].panes["a"].restart) == ""


async def test_expand_and_collapse_fold(store):
    await do(store, web.open_tab("t"))
    await do(store, web.expand("t", "a"))
    await do(store, web.expand("t", "a"))
    assert await store.read(tabs["t"].expanded.extract()) == {"a": True}
    await do(store, web.collapse("t", "a"))
    await do(store, web.collapse("t", "a"))
    assert await store.read(tabs["t"].expanded.extract()) == {}
    with pytest.raises(Missing):
        await do(store, web.expand("nope", "a"))


async def test_reveal_opens_the_branches_above_a_plane_in_that_tab_only(store):
    await plane(store, "a")
    await plane(store, "b", parent="a")
    await plane(store, "c", parent="b")
    await plane(store, "d", parent="c")
    await do(store, web.open_tab("t"))
    await do(store, web.open_tab("u"))
    await do(store, web.reveal("t", "d"))
    # Every ancestor, root left out, the plane's own branch left closed.
    assert await store.read(tabs["t"].expanded.extract()) == {"a": True, "b": True, "c": True}
    assert await store.read(tabs["u"].expanded.extract()) == {}
    # A top level plane, or no plane, opens nothing.
    await do(store, web.reveal("u", "a"))
    await do(store, web.reveal("u", "nope"))
    assert await store.read(tabs["u"].expanded.extract()) == {}
    with pytest.raises(Missing):
        await do(store, web.reveal("nope", "d"))


# --- A cell on a pane ---------------------------------------------------------------------


async def test_params_read_the_running_cells_own_pane(store):
    await plane(store, "a")
    await do(store, web.open_tab("t"))
    await do(store, web.set_panes("t", ["a"]))
    await do(store, web.set_pane_params("t", "a", {"id": "42"}))
    run = await store.made(
        nuspace.atomic(nuspace.plane_run.add("a", envs=[["session", "t"]], into=_made()))
    )
    got = await store.run(inside(nuspace.atomic(web.params()), cell="a", run=run))
    assert got == {"id": "42"}


async def test_params_are_empty_for_a_run_on_no_tab(store):
    await plane(store, "a")
    run = await store.made(nuspace.atomic(nuspace.plane_run.add("a", into=_made())))
    got = await store.run(inside(nuspace.atomic(web.params()), cell="a", run=run))
    assert got == {}


async def test_on_params_hears_params_move_without_a_rerun(store):
    """Params are data: the store moves, a cell listening reads the new ones."""
    await plane(store, "a")
    await do(store, web.open_tab("t"))
    await do(store, web.set_panes("t", ["a"]))
    await do(store, web.set_pane_params("t", "a", {"id": "42"}))
    run = await store.made(
        nuspace.atomic(nuspace.plane_run.add("a", envs=[["session", "t"]], into=_made()))
    )
    seen = nu.WaitUntil(
        nuspace.atomic(web.on_params()), nuspace.atomic(web.params() == {"id": "43"})
    )
    waiting = asyncio.create_task(store.run(inside(seen, cell="a", run=run)))
    await asyncio.sleep(0.1)
    assert not waiting.done()
    await do(store, web.set_pane_params("t", "a", {"id": "43"}))
    await asyncio.wait_for(waiting, 3.0)


def _made():
    from _support.made import MADE

    return MADE


async def test_href_encodes_like_the_browser():
    got, _ = await nu.arun(web.href("p 1", {"q": "a b", "gone": None}))
    assert got == "/c/~p%201?q=a+b" or got == "/c/~p%201?q=a%20b"


def test_url_is_href_in_plain_python():
    assert web.url("p 1") == "/c/~p%201"
    assert web.url("p", {"id": 3, "gone": None}) == "/c/~p?id=3"
    assert web.url("p", None) == "/c/~p"


def test_path_url_spells_a_cell_by_its_names():
    path_url = web.interactions.path_url
    assert path_url("/a b/c") == "/c/a%20b/c"
    assert path_url("/a", {"id": 3, "gone": None}) == "/c/a?id=3"
    assert path_url("/") == "/c/"


async def test_href_and_url_spell_one_url():
    params = {"q": "a b", "n": 2, "gone": None}
    got, _ = await nu.arun(web.href("p 1", params))
    assert got == web.url("p 1", params)


#: nu's shared query cases, the ones the browser's encoder is checked against too.
FIXTURES = Path(__file__).resolve().parents[3] / "nu" / "tests" / "fixtures" / "query.json"


def _encode_cases() -> list[dict]:
    return json.loads(FIXTURES.read_text())["encode"] if FIXTURES.exists() else []


@pytest.mark.skipif(not FIXTURES.exists(), reason="no nu checkout beside nuspace")
@pytest.mark.parametrize("case", _encode_cases())
async def test_href_query_is_nus_encoding(case):
    got, _ = await nu.arun(web.href("p", case["query"]))
    assert got == ("/c/~p?" + case["string"] if case["string"] else "/c/~p")


class _Recording:
    """A session that keeps the frames it is sent."""

    def __init__(self) -> None:
        self.frames: list = []

    async def send(self, frame: object) -> None:
        self.frames.append(frame)


async def _drawn(store, term) -> dict:
    session = _Recording()
    await nu.arun(nuspace.atomic(term), store.ctx.bind(Session, session))
    return {f.ref: f.payload for f in session.frames}


async def test_link_draws_title_and_icon(store):
    await plane(store, "a", name="Movies", icon="emoji:🎬")
    await plane(store, "b")
    got = await _drawn(store, web.link(nustd.ui.PageLinkRef("l"), "a", params={"id": "1"}))
    assert got[("l",)]["href"] == "/c/~a?id=1" and got[("l",)]["title"] == "Movies"
    got = await _drawn(store, web.link(nustd.ui.LinkRef("k"), "b"))
    assert got[("k",)] == {"href": "/c/~b", "label": "b"}
    page = web.link(nustd.ui.PageLinkRef("n"), "a", description="Daily")
    got = await _drawn(store, page)
    assert got[("n",)] == {"href": "/c/~a", "title": "Movies", "icon": "🎬", "description": "Daily"}
    with pytest.raises(TypeError):
        web.link(nustd.ui.TextRef("t"), "a")


async def test_link_to_a_plane_not_there_still_draws(store):
    got = await _drawn(store, web.link(nustd.ui.LinkRef("k"), "nowhere", label="Gone"))
    assert got[("k",)] == {"href": "/c/~nowhere", "label": "Gone"}
    got = await _drawn(store, web.link(nustd.ui.PageLinkRef("l"), "nowhere"))
    assert got[("l",)]["title"] == "Untitled"


async def test_plane_link_is_a_link_cell_value(store):
    await plane(store, "a", name="Movies", icon="emoji:🎬")
    got = await store.read(web.plane_link("a", {"id": 1}))
    assert got == {"id": "a", "title": "Movies", "icon": "🎬", "href": "/c/~a?id=1"}
    got = await store.read(web.plane_link("nowhere"))
    assert got == {"id": "nowhere", "title": "Untitled", "icon": "", "href": "/c/~nowhere"}


async def test_root_is_never_a_pane(store):
    await do(store, web.open_tab("t"))
    with pytest.raises(Missing):
        await do(store, web.set_panes("t", [ROOT]))
    assert await store.read(Space.nodes.contains(ROOT))
