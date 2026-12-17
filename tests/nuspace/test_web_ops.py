"""``nuspace.web``: each op's writes, its raises, and the reads a cell on a slot makes.

Every op is a bare term, run here inside ``nuspace.atomic`` as a caller
would.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from _support import fixed

import nu
import nuspace
import nuspace.web as web
import nustd.ui
from nuspace.errors import Exists, Missing, Refused, Removed
from nuspace.kernel.here import inside
from nuspace.shapes import ROOT, Space
from nuspace.web.shapes import PAGE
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
    await do(store, fixed.plane(parent, PROG, id=pid, **kw))
    return pid


# --- Recents ------------------------------------------------------------------------------


async def test_visit_moves_to_the_front_and_caps(store):
    for i in range(web.RECENTS_CAP + 2):
        await plane(store, f"p{i}")
        await do(store, web.visit(nuspace.Cell.from_id(f"p{i}")))
    await do(store, web.visit(nuspace.Cell.from_id("p5")))
    recents = await store.read(nu.list(web.Web.recents))
    assert len(recents) == web.RECENTS_CAP
    assert recents[:2] == [[ROOT, "p5"], [ROOT, f"p{web.RECENTS_CAP + 1}"]]
    last = [chain[-1] for chain in recents]
    assert "p0" not in last
    assert last.count("p5") == 1


async def test_visit_keeps_the_chain_and_dedupes_by_its_last_id(store):
    await plane(store, "a")
    await plane(store, "b", parent="a")
    await do(store, web.visit(nuspace.Cell.from_id("b")))
    await do(store, web.visit(nuspace.Cell.from_id("a")))
    await do(store, web.visit(nuspace.Cell.from_path("/a/b")))
    assert await store.read(nu.list(web.Web.recents)) == [[ROOT, "a", "b"], [ROOT, "a"]]


async def test_visit_skips_system_and_dot_named_planes(store):
    await plane(store, "sys", system=True)
    await plane(store, "dot", name=".hidden")
    await do(store, web.visit(nuspace.Cell.from_id("sys")))
    await do(store, web.visit(nuspace.Cell.from_id("dot")))
    assert await store.read(nu.list(web.Web.recents.fallback([]))) == []


async def test_visit_raises_for_missing_removed_a_cell_or_root(store):
    with pytest.raises(Missing):
        await do(store, web.visit(nuspace.Cell.from_id("nope")))
    await plane(store, "gone")
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("gone")))
    with pytest.raises(Removed):
        await do(store, web.visit(nuspace.Cell.from_id("gone")))
    await plane(store, "a")
    await do(store, fixed.cell("a", "x = 1", id="c1", fabrics=[]))
    with pytest.raises(Refused):
        await do(store, web.visit(nuspace.Cell.from_id("c1")))
    with pytest.raises((Refused, Missing)):
        await do(store, web.visit(nuspace.Cell.from_id(ROOT)))


# --- Tabs and slots -----------------------------------------------------------------------


def shown(**slots: str) -> tuple[list[str], dict[str, str]]:
    """``set_slots``' order and planes from ``slot=plane`` pairs, in the order given."""
    return list(slots), dict(slots)


async def test_open_and_close_tab(store):
    await do(store, web.open_tab("t1"))
    assert await store.read(tabs["t1"].extract()) == {
        "order": [],
        "slots": {},
        "watched": {"nodes": {}, "sources": {}, "entries": {}, "runs": {}},
        "expanded": {},
        "tray": {},
    }
    with pytest.raises(Exists):
        await do(store, web.open_tab("t1"))
    await do(store, web.close_tab("t1"))
    assert not await store.read(tabs.contains("t1"))
    with pytest.raises(Missing):
        await do(store, web.close_tab("t1"))


async def test_set_slots_adds_new_slots_drops_closed_and_keeps_order(store):
    for p in ("a", "b", "c"):
        await plane(store, p)
    await do(store, web.open_tab("t"))
    await do(store, web.set_slots("t", *shown(pa="a", pb="b")))
    await do(store, web.set_slot_params("t", "pa", {"row": "1"}))
    await do(store, web.set_slots("t", *shown(pb="b", pa="a", pc="c")))
    tab = await store.read(tabs["t"].extract())
    assert tab["order"] == ["pb", "pa", "pc"]
    assert tab["slots"]["pa"]["params"] == {"row": "1"}
    opened = tab["slots"]["pc"].pop("opened")
    assert opened.startswith("so_")
    assert tab["slots"]["pc"] == {
        "plane": "c",
        "params": {},
        "run": "",
        "restart": "",
        "viewer": "",
        "window": PAGE,
    }
    await do(store, web.set_slots("t", *shown(pc="c")))
    tab = await store.read(tabs["t"].extract())
    assert tab["order"] == ["pc"]
    assert set(tab["slots"]) == {"pc"}
    # A slot kept keeps its open; one closed and opened again is a new open.
    assert tab["slots"]["pc"]["opened"] == opened
    await do(store, web.set_slots("t", [], {}))
    await do(store, web.set_slots("t", *shown(pc="c")))
    assert await store.read(tabs["t"].slots["pc"].opened) not in ("", opened)


async def test_one_plane_shows_in_two_slots_each_its_own(store):
    await plane(store, "a")
    await do(store, web.open_tab("t"))
    await do(store, web.set_slots("t", *shown(left="a", right="a")))
    await do(store, web.set_slot_params("t", "left", {"id": "1"}))
    await do(store, web.set_slot_params("t", "right", {"id": "2"}))
    await do(store, web.restart_slot("t", "left"))
    slots = (await store.read(tabs["t"].extract()))["slots"]
    assert slots["left"]["plane"] == slots["right"]["plane"] == "a"
    assert (slots["left"]["params"], slots["right"]["params"]) == ({"id": "1"}, {"id": "2"})
    assert slots["left"]["restart"] != "" and slots["right"]["restart"] == ""
    assert slots["left"]["opened"] != slots["right"]["opened"]


async def test_a_slot_listed_with_another_plane_is_a_new_slot(store):
    await plane(store, "a")
    await plane(store, "b")
    await do(store, web.open_tab("t"))
    await do(store, web.set_slots("t", *shown(p="a")))
    await do(store, web.set_slot_params("t", "p", {"id": "1"}))
    opened = await store.read(tabs["t"].slots["p"].opened)
    await do(store, web.set_slots("t", *shown(p="b")))
    row = await store.read(tabs["t"].slots["p"].extract())
    assert row["plane"] == "b" and row["params"] == {}
    assert row["opened"] != opened


async def test_set_slots_keeps_a_slot_whose_plane_was_removed_since(store):
    await plane(store, "a")
    await plane(store, "b")
    await do(store, web.open_tab("t"))
    await do(store, web.set_slots("t", *shown(pa="a")))
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("a")))
    await do(store, web.set_slots("t", *shown(pa="a", pb="b")))
    assert await store.read(nu.list(tabs["t"].order)) == ["pa", "pb"]


async def test_set_slots_opens_a_plane_missing_or_with_no_view(store):
    await plane(store, "off")
    await do(store, web.open_tab("t"))
    await do(store, web.set_slots("t", *shown(pg="ghost", po="off")))
    tab = await store.read(tabs["t"].extract())
    assert tab["order"] == ["pg", "po"]
    opened = tab["slots"]["po"].pop("opened")
    assert opened.startswith("so_")
    assert tab["slots"]["po"] == {
        "plane": "off",
        "params": {},
        "run": "",
        "restart": "",
        "viewer": "",
        "window": PAGE,
    }


async def test_set_slots_raises(store):
    await plane(store, "a")
    with pytest.raises(Missing):
        await do(store, web.set_slots("nope", *shown(pa="a")))
    await do(store, web.open_tab("t"))
    with pytest.raises(Refused):
        await do(store, web.set_slots("t", ["pa", "pa"], {"pa": "a"}))
    with pytest.raises(Refused):
        await do(store, web.set_slots("t", [""], {"": "a"}))
    # A slot with no plane, or an empty one.
    with pytest.raises(Refused):
        await do(store, web.set_slots("t", ["pa"], {}))
    with pytest.raises(Refused):
        await do(store, web.set_slots("t", *shown(pa="")))
    # Nothing landed: each raise aborted its commit.
    assert await store.read(tabs["t"].extract()) == {
        "order": [],
        "slots": {},
        "watched": {"nodes": {}, "sources": {}, "entries": {}, "runs": {}},
        "expanded": {},
        "tray": {},
    }


async def test_a_slot_listed_with_another_viewer_is_a_new_slot(store):
    """The viewer override rides the slot: changed, the slot opens again; unknown, refused."""
    await plane(store, "a")
    await do(store, web.open_tab("t"))
    await do(store, web.set_slots("t", ["p"], {"p": "a"}, {"p": "explorer"}))
    row = tabs["t"].slots["p"]
    assert await store.read(row.viewer) == "explorer"
    opened = await store.read(row.opened)
    # The same viewer again: the same open.
    await do(store, web.set_slots("t", ["p"], {"p": "a"}, {"p": "explorer"}))
    assert await store.read(row.opened) == opened
    # Left out is the rule: another viewer, a new open.
    await do(store, web.set_slots("t", ["p"], {"p": "a"}))
    assert await store.read(row.viewer) == ""
    assert await store.read(row.opened) != opened
    with pytest.raises(Refused):
        await do(store, web.set_slots("t", ["q"], {"q": "a"}, {"q": "inspector"}))


async def test_watch_keeps_the_keys_a_tab_reads_per_table(store):
    await do(store, web.open_tab("t"))
    entries = tabs["t"].watched.entries
    await do(store, web.watch("t", "entries", "/@a", True))
    await do(store, web.watch("t", "entries", "/@a/@c1", True))
    # A resend holds one key; a let go of one not held moves nothing.
    await do(store, web.watch("t", "entries", "/@a", True))
    await do(store, web.watch("t", "entries", "/@nope", False))
    assert sorted(await store.read(nu.list(entries.keys()))) == ["/@a", "/@a/@c1"]
    await do(store, web.watch("t", "entries", "/@a", False))
    assert await store.read(nu.list(entries.keys())) == ["/@a/@c1"]
    await do(store, web.watch("t", "runs", "r1/c1", True))
    assert await store.read(nu.list(tabs["t"].watched.runs.keys())) == ["r1/c1"]
    with pytest.raises(Refused):
        await do(store, web.watch("t", "tables", "x", True))
    with pytest.raises(Refused):
        await do(store, web.watch("t", "nodes", "", True))
    with pytest.raises(Missing):
        await do(store, web.watch("nope", "nodes", "x", True))
    # Closed, the tab's watches go with it.
    await do(store, web.close_tab("t"))
    assert await store.read(tabs.contains("t")) is False


async def test_page_explorer_grows_the_window_a_page(store):
    await plane(store, "a")
    await do(store, web.open_tab("t"))
    await do(store, web.set_slots("t", *shown(pa="a")))
    await do(store, web.page_explorer("t", "pa"))
    assert await store.read(tabs["t"].slots["pa"].window) == 2 * PAGE
    with pytest.raises(Missing):
        await do(store, web.page_explorer("t", "gone"))


async def test_a_tray_command_queues_on_its_tab_in_order(store):
    await do(store, web.open_tab("t"))
    await do(store, web.tray("t").open("a", "side"))
    await do(store, web.tray("t").close("a"))
    queued = list((await store.read(tabs["t"].tray.extract())).values())
    assert queued == [
        {"op": "open", "plane": "a", "mode": "side"},
        {"op": "close", "plane": "a", "mode": ""},
    ]
    with pytest.raises(Refused):
        await do(store, web.tray("t").open("a", "sideways"))
    with pytest.raises(Missing):
        await do(store, web.tray("nope").close("a"))


async def test_slot_ops_raise_without_the_slot(store):
    await plane(store, "a")
    await do(store, web.open_tab("t"))
    with pytest.raises(Missing):
        await do(store, web.set_slot_params("t", "pa", {}))
    with pytest.raises(Missing):
        await do(store, web.restart_slot("t", "pa"))
    # A plane id is not a slot id.
    await do(store, web.set_slots("t", *shown(pa="a")))
    with pytest.raises(Missing):
        await do(store, web.restart_slot("t", "a"))


async def test_restart_slot_writes_a_new_token_each_time(store):
    await plane(store, "a")
    await do(store, web.open_tab("t"))
    await do(store, web.set_slots("t", *shown(pa="a")))
    token = tabs["t"].slots["pa"].restart
    await do(store, web.restart_slot("t", "pa"))
    first = await store.read(token)
    await do(store, web.restart_slot("t", "pa"))
    assert first != "" and await store.read(token) != first


# --- restart_cell: without a kernel, the Run records written by hand --------------------


async def began(store, run: str) -> str:
    """A new attempt of ``run`` under its token, as its body begins it: the attempt id."""
    ran = Space.runs[run].token.fallback("")
    return await store.made(
        nuspace.atomic(nuspace.run.begin(run, version=1, ran=ran, into=_made()))
    )


async def child(store, run: str, cell: str) -> str:
    """The child Run of ``cell`` under ``run``, made when there is none."""
    return await store.made(nuspace.atomic(nuspace.run.ensure_child(run, cell, into=_made())))


async def slot_on(
    store, *, run: bool = False, started: bool = False, ended: bool = False, running=("c1", "c2")
):
    """Tab ``t`` with slot ``pa`` on plane ``a`` (cells ``c1``, ``c2``), its run as asked: its id, or ``""``.

    A started run is running, with a running child Run of each cell in ``running``.
    """
    await plane(store, "a")
    for c in ("c1", "c2"):
        await do(store, fixed.cell("a", "x = 1", id=c, fabrics=[]))
    await do(store, web.open_tab("t"))
    await do(store, web.set_slots("t", *shown(pa="a")))
    if run:
        env = {"web": {"sid": "t", "slot": "pa"}}
        made = await store.made(
            nuspace.atomic(nuspace.run.add(nuspace.Cell.from_id("a"), env=env, into=_made()))
        )
        await do(store, tabs["t"].slots["pa"].run.set(made))
        if started:
            attempt = await began(store, made)
            for c in running:
                await began(store, await child(store, made, c))
            if ended:
                await do(store, nuspace.run.end(made, attempt, "ok"))
        return made
    return ""


def run_of(run: str, cell: str):
    """The child Run of ``cell`` under ``run``, ``{}`` for none."""
    kid = nuspace.run.child_of(run, cell)
    row = Space.runs[kid]
    return nu.If(nu.Str(kid) != "", row.extract(), nu.Literal({}))


async def test_restart_cell_in_a_started_run_restarts_its_own_run(store):
    run = await slot_on(store, run=True, started=True)
    old = await store.read(run_of(run, "c1"))
    other = await store.read(run_of(run, "c2"))
    await store.run(web.restart_cell("t", "pa", "c1"))
    row = await store.read(run_of(run, "c1"))
    # A new token on the same Run: the plane's prog cancels the attempt and begins a new one.
    assert row["token"].startswith("t_") and row["token"] != old["token"]
    assert row["attempt"] == old["attempt"]
    assert await store.read(nuspace.run.child_of(run, "c1")) != ""
    # The other cell runs on; the slot's run is the same; no slot restart asked.
    assert await store.read(run_of(run, "c2")) == other
    assert await store.read(tabs["t"].slots["pa"].run) == run
    assert await store.read(tabs["t"].slots["pa"].restart) == ""


async def test_restart_cell_with_no_run_yet_makes_it_and_gives_it_a_token(store):
    run = await slot_on(store, run=True, started=True, running=("c2",))
    other = await store.read(run_of(run, "c2"))
    await store.run(web.restart_cell("t", "pa", "c1"))
    row = await store.read(run_of(run, "c1"))
    # Made pending, under the slot's run: the prog begins it on that Run.
    assert row["token"].startswith("t_")
    assert row["state"] == "pending" and row["parent_run"] == run
    assert await store.read(run_of(run, "c2")) == other
    assert await store.read(tabs["t"].slots["pa"].restart) == ""


async def test_restart_cell_in_a_run_not_started_stays_in_the_run(store):
    """A pending run is live: the cell's Run is made there, and the run begins every cell anyway."""
    run = await slot_on(store, run=True)
    await store.run(web.restart_cell("t", "pa", "c1"))
    assert (await store.read(run_of(run, "c1")))["token"].startswith("t_")
    assert await store.read(tabs["t"].slots["pa"].restart) == ""


async def test_restart_cell_with_no_run_restarts_the_slot(store):
    await slot_on(store)
    await store.run(web.restart_cell("t", "pa", "c1"))
    token = await store.read(tabs["t"].slots["pa"].restart)
    assert token != ""
    await store.run(web.restart_cell("t", "pa", "c2"))
    assert await store.read(tabs["t"].slots["pa"].restart) not in ("", token)


async def test_restart_cell_on_an_ended_run_restarts_the_cell_and_the_slot(store):
    run = await slot_on(store, run=True, started=True, ended=True)
    before = await store.read(run_of(run, "c1"))
    await store.run(web.restart_cell("t", "pa", "c1"))
    assert await store.read(tabs["t"].slots["pa"].restart) != ""
    row = await store.read(run_of(run, "c1"))
    assert row["token"] != before["token"]
    assert row["attempt"] == before["attempt"]


async def test_restart_cell_restarts_in_its_own_slot_only(store):
    """Two slots on one plane: two runs; a cell restarted in one leaves the other's Run."""
    run = await slot_on(store, run=True, started=True)
    await do(store, web.set_slots("t", *shown(pa="a", pb="a")))
    env = {"web": {"sid": "t", "slot": "pb"}}
    other = await store.made(
        nuspace.atomic(nuspace.run.add(nuspace.Cell.from_id("a"), env=env, into=_made()))
    )
    await do(store, tabs["t"].slots["pb"].run.set(other))
    await began(store, other)
    await began(store, await child(store, other, "c1"))
    held = await store.read(run_of(other, "c1"))
    await store.run(web.restart_cell("t", "pa", "c1"))
    assert (await store.read(run_of(run, "c1")))["token"].startswith("t_")
    assert await store.read(run_of(other, "c1")) == held


async def test_restart_cell_raises(store):
    await slot_on(store)
    await plane(store, "b")
    await do(store, fixed.cell("b", "x = 1", id="cb", fabrics=[]))
    with pytest.raises(Missing):
        await store.run(web.restart_cell("t", "pa", "ghost"))
    with pytest.raises(Missing):
        await store.run(web.restart_cell("t", "pa", "cb"))
    with pytest.raises(Missing):
        await store.run(web.restart_cell("nope", "pa", "c1"))
    with pytest.raises(Missing):
        await store.run(web.restart_cell("t", "nope", "c1"))
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("c2")))
    with pytest.raises(Removed):
        await store.run(web.restart_cell("t", "pa", "c2"))
    assert await store.read(tabs["t"].slots["pa"].restart) == ""


async def test_expand_and_collapse_fold(store):
    await do(store, web.open_tab("t"))
    await do(store, web.expand("t", "a"))
    await do(store, web.expand("t", "a"))
    assert await store.read(tabs["t"].expanded.extract()) == {"a": PAGE}
    # A page more, then the same expand again keeps the size it has.
    await do(store, web.page_branch("t", "a"))
    await do(store, web.expand("t", "a"))
    assert await store.read(tabs["t"].expanded.extract()) == {"a": 2 * PAGE}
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
    assert await store.read(tabs["t"].expanded.extract()) == {"a": PAGE, "b": PAGE, "c": PAGE}
    assert await store.read(tabs["u"].expanded.extract()) == {}
    # A top level plane, or no plane, opens nothing.
    await do(store, web.reveal("u", "a"))
    await do(store, web.reveal("u", "nope"))
    assert await store.read(tabs["u"].expanded.extract()) == {}
    with pytest.raises(Missing):
        await do(store, web.reveal("nope", "d"))


# --- A cell on a slot ---------------------------------------------------------------------


def on_tab(sid: str, slot: str) -> dict:
    """The env nav gives a slot's run."""
    return {"web": {"sid": sid, "slot": slot}}


async def test_params_read_the_running_cells_own_slot(store):
    await plane(store, "a")
    await do(store, web.open_tab("t"))
    await do(store, web.set_slots("t", *shown(left="a", right="a")))
    await do(store, web.set_slot_params("t", "left", {"id": "42"}))
    await do(store, web.set_slot_params("t", "right", {"id": "7"}))
    for slot, want in (("left", {"id": "42"}), ("right", {"id": "7"})):
        env = on_tab("t", slot)
        run = await store.made(
            nuspace.atomic(nuspace.run.add(nuspace.Cell.from_id("a"), env=env, into=_made()))
        )
        got = await store.run(
            inside(nuspace.atomic(web.params()), cell=nuspace.Cell.from_id("a"), run=run, env=env)
        )
        assert got == want
        assert (
            await store.run(inside(web.slot_id(), cell=nuspace.Cell.from_id("a"), run=run, env=env))
            == slot
        )


async def test_params_are_empty_for_a_run_on_no_tab(store):
    await plane(store, "a")
    run = await store.made(nuspace.atomic(nuspace.run.add(nuspace.Cell.from_id("a"), into=_made())))
    got = await store.run(
        inside(nuspace.atomic(web.params()), cell=nuspace.Cell.from_id("a"), run=run)
    )
    assert got == {}
    assert await store.run(inside(web.slot_id(), cell=nuspace.Cell.from_id("a"), run=run)) == ""


async def test_on_params_hears_params_move_without_a_rerun(store):
    """Params are data: the store moves, a cell listening reads the new ones."""
    await plane(store, "a")
    await do(store, web.open_tab("t"))
    await do(store, web.set_slots("t", *shown(left="a", right="a")))
    await do(store, web.set_slot_params("t", "left", {"id": "42"}))
    env = on_tab("t", "left")
    run = await store.made(
        nuspace.atomic(nuspace.run.add(nuspace.Cell.from_id("a"), env=env, into=_made()))
    )
    seen = nu.WaitUntil(
        nuspace.atomic(web.on_params()), nuspace.atomic(web.params() == {"id": "43"})
    )
    waiting = asyncio.create_task(
        store.run(inside(seen, cell=nuspace.Cell.from_id("a"), run=run, env=env))
    )
    await asyncio.sleep(0.1)
    # The other slot's params are not this cell's.
    await do(store, web.set_slot_params("t", "right", {"id": "43"}))
    await asyncio.sleep(0.1)
    assert not waiting.done()
    await do(store, web.set_slot_params("t", "left", {"id": "43"}))
    await asyncio.wait_for(waiting, 3.0)


def _made():
    from _support.made import MADE

    return MADE


async def test_href_encodes_like_the_browser():
    got, _ = await nu.arun(web.href("p 1", {"q": "a b", "gone": None}))
    assert got == "/c/@p%201?q=a+b" or got == "/c/@p%201?q=a%20b"


def test_url_is_href_in_plain_python():
    assert web.url("p 1") == "/c/@p%201"
    assert web.url("p", {"id": 3, "gone": None}) == "/c/@p?id=3"
    assert web.url("p", None) == "/c/@p"


def test_path_url_spells_a_cell_by_its_names():
    path_url = web.ops.urls.path_url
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
    assert got == ("/c/@p?" + case["string"] if case["string"] else "/c/@p")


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
    assert got[("l",)]["href"] == "/c/@a?id=1" and got[("l",)]["title"] == "Movies"
    got = await _drawn(store, web.link(nustd.ui.LinkRef("k"), "b"))
    assert got[("k",)] == {"href": "/c/@b", "label": "b"}
    page = web.link(nustd.ui.PageLinkRef("n"), "a", description="Daily")
    got = await _drawn(store, page)
    assert got[("n",)] == {
        "href": "/c/@a",
        "title": "Movies",
        "icon": "emoji:🎬",
        "description": "Daily",
    }
    with pytest.raises(TypeError):
        web.link(nustd.ui.TextRef("t"), "a")


async def test_link_to_a_plane_not_there_still_draws(store):
    got = await _drawn(store, web.link(nustd.ui.LinkRef("k"), "nowhere", label="Gone"))
    assert got[("k",)] == {"href": "/c/@nowhere", "label": "Gone"}
    got = await _drawn(store, web.link(nustd.ui.PageLinkRef("l"), "nowhere"))
    assert got[("l",)]["title"] == "Untitled"


async def test_plane_link_is_a_link_cell_value(store):
    await plane(store, "a", name="Movies", icon="emoji:🎬")
    got = await store.read(web.plane_link("a", {"id": 1}))
    assert got == {"id": "a", "title": "Movies", "icon": "emoji:🎬", "href": "/c/@a?id=1"}
    # No icon of its own: the gricon of its id's tail, as the sidebar draws it.
    await plane(store, "quiet-breeze-k3XaPq")
    got = await store.read(web.plane_link("quiet-breeze-k3XaPq"))
    assert got["icon"] == "gricon:k3XaPq"
    got = await store.read(web.plane_link("nowhere"))
    assert got == {
        "id": "nowhere",
        "title": "Untitled",
        "icon": "gricon:nowhere",
        "href": "/c/@nowhere",
    }


async def test_root_is_never_a_slot(store):
    await do(store, web.open_tab("t"))
    with pytest.raises(Missing):
        await do(store, web.set_slots("t", ["pa"], {"pa": ROOT}))
    assert await store.read(Space.nodes.contains(ROOT))
