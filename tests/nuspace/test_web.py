"""The web device without a server or a browser.

What can be checked in process: the web selector builds a body that pickles
and roots a cell's ui under its slot, a worker unpickling it imports no web
server, web's driver compiles and validates, the device's reads (store
rows, statuses, infos, fallbacks, transfer targets) answer the right dicts
against a store written through ops, and one tab, live over a fake
session: SpaceRef and ShellRef events run ops, store changes ship into the
slots and the rows the tab watches, and a failed event toasts.
"""

from __future__ import annotations

import asyncio
import pickle
import re
import subprocess
import sys
from pathlib import Path

import pytest
from _support import fixed
from _support.made import MADE
from _support.roles import install_roles
from _support.session import FakeSession as _FakeSession
from _support.specs import TEXT_SRC

import nu
import nuspace
import nuspace.web as web
import nustd.blob
import nustd.ui
import nustd.ws_server
from nu.lang import UNSET, wire
from nuspace.cell import Cell
from nuspace.errors import Missing
from nuspace.kernel.here import Here
from nuspace.ops.node import DEFAULT_ICON
from nuspace.shapes import (
    EXIT_CANCELLED,
    EXIT_FAILED,
    EXIT_INTERRUPTED,
    EXIT_KILLED,
    EXIT_LOST,
    EXIT_OK,
    EXIT_REVOKED,
    ROOT,
    Space,
)
from nuspace.utils.tree import entry, parent_of
from nuspace.web.device.driver import ensure_favorites
from nuspace.web.drivers.shell import slash_entries
from nuspace.web.drivers.sidebar import registered_entries
from nuspace.web.drivers.slot import fallback_of
from nuspace.web.ops.info import (
    ADDRESS_SEP,
    cell_info,
    entry_row,
    info,
    node_row,
    permalink,
    plane_facts,
    plane_info,
    run_at,
    run_row,
    source_row,
    targets,
    trail,
)
from nuspace.web.ops.space import PROGRAM
from nuspace.web.ops.specs import registry, scan
from nuspace.web.refs import plane as refs_plane
from nuspace.web.refs.shell import Shell
from nuspace.web.shapes import PAGE, Web
from nuspace.web.tab import selectors as web_selectors
from nuspace.web.tab.rooting import CellRoot
from nuspace.web.tab.selectors import NO_ADDRESS, OffTab, OnTab
from nustd.ui.core.session import Session
from nustd.ws_server import SessionId
from nustd.ws_server.fabric import _Connection


#: The tests' PlaneSpecs and CellSpecs (``_support.specs``), scanned once.
REGISTRY = nu.run(registry(["testing"]))[0]
PLANES = list(REGISTRY.planes.values())
CELLS = list(REGISTRY.cells.values())

#: The text CellSpec's registered name, what a cell made from it records as ``spec``.
TEXT = "testing.text"


async def do(store, term):
    return await store.run(nuspace.atomic(term))


#: A plane's prog: it runs no cell.
PROG = "def out():\n    return nu.Noop()\n"


async def plane(store, pid, name="", *, parent=ROOT, **kw):
    """A plane ``pid`` under ``parent``, named ``name``, else after its id."""
    await do(store, fixed.plane(parent, PROG, id=pid, name=name or pid, **kw))


def ensure() -> nu.Nu:
    """The role planes, as nuverse's install trees make them, then Favorites, as web's init does."""
    return install_roles() >> ensure_favorites()


# --- The web selector ---------------------------------------------------------------


#: A run nav adds for slot ``x1`` of tab ``tab-7``, and its cell.
ENV = {"web": {"sid": "tab-7", "slot": "x1"}}
CHAIN = [ROOT, "p1", "c1"]
CELL = Cell.from_entry(CHAIN)


def _body():
    """A cell's program as the ``.web`` selector wraps it for a run on a tab."""
    (on_tab,) = OnTab()(CELL, ENV)
    return on_tab(nustd.ui.TextRef("t").set("hi"))


def test_the_web_selector_builds_a_body_that_pickles():
    body = _body()
    assert isinstance(body, nu.Nu)
    assert isinstance(wire.loads(wire.dumps(body)), nu.Nu)
    rewrite = CellRoot(Shell.shell, "x1", "r1", "c1")
    assert pickle.loads(pickle.dumps(rewrite)) is not None  # noqa: S301


def test_rewrite_roots_bare_ui_under_the_cell():
    rewrite = CellRoot(Shell.shell, "x1", "r1", "c1")
    bare = nustd.ui.TextRef("hello").set(nu.Str("hi"))
    assert rewrite(bare) is not bare
    # A store chain is not a ui chain: left alone.
    stored = Space.nodes["p1"].icon.set(nu.Str("x"))
    assert rewrite(stored) is stored


async def test_a_cells_refs_land_in_a_column_with_no_gap():
    """The cell's own node, under its slot, holds what it draws and adds no spacing of its own."""
    rooted = CellRoot(Shell.shell, "x1", "r1", "c1")(nustd.ui.TextRef("t").set("hi"))
    session = FakeSession()
    await nu.arun(rooted, nu.Context().bind(Session, session))
    (frame,) = session.frames
    cell = next(step for step in frame.chain if step[0] == "c1")
    assert cell[1] == "Column" and cell[2] == {"gap": 0}
    assert tuple(frame.ref) == ("shell", "ui", "x1", "r1", "c1", "t")


async def test_the_web_selector_roots_the_ui_under_the_slot_its_env_names(monkeypatch):
    """One cell run from two slots draws in each slot's run's own node, its old drawing erased first."""
    monkeypatch.setattr(web_selectors, "piped_session", lambda _at, _sid, body, **_: body)
    entry = OnTab()
    for slot in ("left", "right"):
        env = {"web": {"sid": "tab-7", "slot": slot}}
        session = FakeSession()
        (on_tab,) = entry(CELL, env)
        # Here placed as the run binds it: the selector reads the node off it, no store.
        term = nu.let(Here, on_tab(nustd.ui.TextRef("t").set("hi")), cell=CHAIN, run="r1", env=env)
        await nu.arun(term, nu.Context().bind(Session, session))
        assert session.erased("shell", "ui", slot, "r1", "c1")
        drawn = [tuple(f.ref) for f in session.frames if f.op != "remove"]
        assert drawn == [("shell", "ui", slot, "r1", "c1", "t")]


async def test_a_cell_cancelled_loses_its_drawing_and_one_that_ends_keeps_it(monkeypatch):
    """A cell's drawing lives while it is in its run's set: cancelled (it left), erased; returned or raised, kept."""
    monkeypatch.setattr(web_selectors, "piped_session", lambda _at, _sid, body, **_: body)
    (on_tab,) = OnTab()(CELL, ENV)
    at = ("shell", "ui", "x1", "r1", "c1")

    async def ran(prog: nu.Nu, *, cancel: bool = False) -> FakeSession:
        session = FakeSession()
        term = nu.let(Here, on_tab(prog), cell=CHAIN, run="r1", env=ENV)
        task = asyncio.create_task(nu.arun(term, nu.Context().bind(Session, session)))
        if cancel:
            await _until(lambda: any(f.op != "remove" for f in session.frames))
            task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        return session

    drawn = nustd.ui.TextRef("t").set("hi")
    ended = await ran(drawn)
    assert [tuple(f.ref) for f in ended.frames if f.op == "remove"] == [at]
    raised = await ran(drawn >> nu.Raise("boom"))
    assert [tuple(f.ref) for f in raised.frames if f.op == "remove"] == [at]
    left = await ran(drawn >> nu.ForeverDo(nu.Delay(0.05)), cancel=True)
    assert [tuple(f.ref) for f in left.frames if f.op == "remove"] == [at, at]


async def test_the_slots_plane_draws_its_planeref_unrooted_and_unerased(monkeypatch):
    """The plane named in the env gets the session alone: ``here()`` lands at ``shell/ui/<slot>/<run>/<plane>``."""
    monkeypatch.setattr(web_selectors, "piped_session", lambda _at, _sid, body, **_: body)
    env = {"web": {"sid": "tab-7", "slot": "left", "plane": "p1"}}
    (on_tab,) = OnTab()(Cell.from_entry([ROOT, "p1"]), env)
    painted = refs_plane.here().paint_protocol()
    bare = nustd.ui.TextRef("t").set("hi")
    session = FakeSession()
    term = nu.let(Here, on_tab(painted >> bare), cell=[ROOT, "p1"], run="r1", env=env)
    await nu.arun(term, nu.Context().bind(Session, session))
    assert not any(f.op == "remove" for f in session.frames)
    first, second = session.frames
    assert tuple(first.ref) == ("shell", "ui", "left", "r1", "p1")
    assert first.payload == {"protocol": 3}
    assert first.chain[-1][1] == "Plane"
    # Not rerooted: a plane's bare ref is its own business, at the path it names.
    assert tuple(second.ref) == ("t",)


async def test_a_tab_node_opens_its_session_at_the_address_its_runs_env_names(monkeypatch):
    """The address comes with the run, for the plane and a cell alike: no store read. None there, it fails."""
    monkeypatch.setattr(web_selectors, "piped_session", lambda at, _sid, body, **_: nu.Str(at))
    for node in (CHAIN, [ROOT, "p1"]):
        env = {"web": {"sid": "tab-7", "slot": "x1", "plane": "p1", "address": "127.0.0.1:4242"}}
        (on_tab,) = OnTab()(Cell.from_entry(node), env)
        term = nu.let(Here, on_tab(nu.Noop()), cell=node, run="r1", env=env)
        assert (await nu.arun(term))[0] == "127.0.0.1:4242"
    (on_tab,) = OnTab()(CELL, ENV)
    term = nu.let(Here, on_tab(nu.Noop()), cell=CHAIN, run="r1", env=ENV)
    with pytest.raises(ConnectionError, match=NO_ADDRESS):
        await nu.arun(term)


async def test_every_node_on_a_tab_runs_with_the_tabs_session_hidden():
    """``*``: a node in a run on a tab finds no session unless its own entry binds one."""
    env = {"web": {"sid": "tab-7", "slot": "left", "plane": "p1"}}
    assert OffTab()(CELL, {}) == ()
    (off,) = OffTab()(CELL, env)
    session = FakeSession()
    with pytest.raises(LookupError):
        await nu.arun(off(nustd.ui.TextRef("t").set("hi")), nu.Context().bind(Session, session))
    assert session.frames == []


def test_worker_unpickling_imports_no_web_server(tmp_path):
    path = tmp_path / "body.pkl"
    path.write_bytes(wire.dumps((_body(), CellRoot(Shell.shell, "x1", "r1", "c1"))))
    code = (
        "import pickle, sys\n"
        "import nuspace.web\n"
        f"pickle.loads(open({str(path)!r}, 'rb').read())\n"
        "bad = [m for m in ('uvicorn', 'starlette') if m in sys.modules]\n"
        "print(bad)\n"
        "sys.exit(1 if bad else 0)\n"
    )
    done = subprocess.run(  # noqa: S603
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=60
    )
    assert done.returncode == 0, done.stdout + done.stderr


def test_the_refs_load_no_op_driver_or_device():
    """The protocol border: every ref module imports, and no op, driver or device module comes with it."""
    code = (
        "import importlib, pkgutil, sys\n"
        "import nuspace.web.refs as refs\n"
        "for m in pkgutil.walk_packages(refs.__path__, refs.__name__ + '.'):\n"
        "    importlib.import_module(m.name)\n"
        "banned = ('nuspace.web.ops', 'nuspace.web.drivers', 'nuspace.web.device')\n"
        "bad = sorted(m for m in sys.modules if m.startswith(banned))\n"
        "print(bad)\n"
        "sys.exit(1 if bad else 0)\n"
    )
    done = subprocess.run(  # noqa: S603
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=60
    )
    assert done.returncode == 0, done.stdout + done.stderr


def test_the_tab_side_loads_no_web_server(tmp_path):
    """The border: a carrier imports ``web.tab`` and unpickles what ``.web`` builds, and no server loads."""
    env = {"web": {"sid": "tab-7", "slot": "left", "plane": "p1"}}
    (on_tab,) = OnTab("/tmp/uploads")(CELL, env)
    body = nu.let(Here, on_tab(nustd.ui.TextRef("t").set("hi")), cell=CHAIN, run="", env=env)
    path = tmp_path / "body.pkl"
    path.write_bytes(wire.dumps(body))
    code = (
        "import pickle, sys\n"
        "import nuspace.web.tab, nuspace.web.tab.selectors, nuspace.web.tab.session\n"
        "import nuspace.web.tab.rooting\n"
        f"pickle.loads(open({str(path)!r}, 'rb').read())\n"
        "bad = sorted(m for m in sys.modules if m.split('.')[0] in ('uvicorn', 'starlette')\n"
        "             or m == 'nuspace.web.device' or m.startswith('nuspace.web.device.'))\n"
        "print(bad)\n"
        "sys.exit(1 if bad else 0)\n"
    )
    done = subprocess.run(  # noqa: S603
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=60
    )
    assert done.returncode == 0, done.stdout + done.stderr


def test_the_driver_compiles_and_validates():
    term = web.driver(
        extensions=["testing"],
        host="127.0.0.1",
        port=0,
        static=None,
        open_browser=False,
        log_level="warning",
        session_address="127.0.0.1:9",
        upload_root="/tmp/nowhere",
        blobs=nustd.blob.FilesBackend("/tmp/nowhere-blobs"),
    )
    nu.validate(nu.compile(term))


@pytest.mark.parametrize("driver", ["kernel", "web"])
def test_a_driver_names_no_file_store_backend_or_process(driver):
    """The border: a driver works on shapes and context. Nothing of an assembly's shows in its code."""
    src = Path(nuspace.__file__).parent / driver
    banned = re.compile(r"\.db\b|Path\(|data_dir|sqlite|redis|\bos\.")
    hits = [
        f"{f.relative_to(src)}:{n}: {line.strip()}"
        for f in sorted(src.rglob("*.py"))
        for n, line in enumerate(f.read_text().splitlines(), 1)
        if banned.search(line)
    ]
    assert hits == []


# --- Sidebar branches ----------------------------------------------------------------


async def test_a_branch_lists_its_live_child_planes_and_never_a_cell(store):
    await plane(store, "p1", "One")
    await plane(store, "p2", "Two", parent="p1", icon="emoji:🎬")
    await plane(store, "p3", "Three", parent="p2")
    await do(store, fixed.cell("p1", "x = 1", id="c1", fabrics=[]))
    # Every plane ships, a dot-named one too: the browser hides it by its name.
    await plane(store, "dot", ".dot")
    await plane(store, "gone", "Gone")
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("gone")))
    assert await store.read(nuspace.plane.child_planes(ROOT)) == ["p1", "dot"]
    assert await store.read(nuspace.plane.child_planes("p1")) == ["p2"]
    assert await store.read(nuspace.plane.child_planes("p3")) == []


def test_registered_entries():
    assert registered_entries(PLANES) == [
        {
            "name": "testing.plain",
            "label": "Plain",
            "group": "",
            "icon": "",
            "description": "",
            "tags": [],
        },
        {
            "name": "testing.jobs",
            "label": "Jobs",
            "group": "",
            "icon": "list",
            "description": "",
            "tags": [],
        },
    ]


# --- What the device reads --------------------------------------------------------


async def test_a_node_row_is_the_node_and_its_source_a_row_of_its_own(store):
    await plane(store, "p1", "Notes", icon="lucide:book", classes=["web"])
    await do(store, fixed.cell("p1", "x = 1", id="c1", name="one", fabrics=["ui"]))
    # The browser gets the node's classes, whoever gave them.
    text = fixed.cell("p1", TEXT_SRC, spec=TEXT, id="c2", name="two", classes=["prose"], fabrics=[])
    await do(store, text)
    assert await store.read(node_row("p1")) == {
        "id": "p1",
        "kind": "plane",
        "classes": ["web"],
        "icon": "lucide:book",
        "spec": "",
        "system": False,
        "draws": False,
    }
    assert await store.read(node_row("c1")) == {
        "id": "c1",
        "kind": "cell",
        "classes": [],
        "icon": "",
        "spec": "",
        "system": False,
        "draws": True,
    }
    row = await store.read(node_row("c2"))
    assert (row["draws"], row["spec"], row["classes"]) == (False, TEXT, ["prose"])
    assert await store.read(source_row("c2")) == {"id": "c2", "source": TEXT_SRC}
    # No node: no row, so the browser drops it.
    assert await store.read(node_row("nope")) is None
    assert await store.read(source_row("nope")) is None


async def test_an_entry_row_is_keyed_by_its_permalink_with_its_named_path(store):
    """A plane is ``/@p``, a leaf cell ``/@p/@c``: one cell linked in two planes is two entries."""
    await plane(store, "home", "home")
    await plane(store, "growth", "growth", parent="home")
    await plane(store, "other", "other")
    await do(store, fixed.cell("growth", "x = 1", id="c1", name="table", fabrics=[]))
    await do(store, nuspace.cell.link(nuspace.Cell.from_id("c1"), "other", name="copy"))
    assert await store.read(permalink([ROOT, "home", "growth"])) == "/@growth"
    assert await store.read(permalink([ROOT, "home", "growth", "c1"])) == "/@growth/@c1"
    assert await store.read(entry_row("/@growth")) == {
        "key": "/@growth",
        "node": "growth",
        "parent": "home",
        "name": "growth",
        "path": "/home/growth",
        "removed": False,
    }
    assert await store.read(entry_row("/@home")) == {
        "key": "/@home",
        "node": "home",
        "parent": "space",
        "name": "home",
        "path": "/home",
        "removed": False,
    }
    leaf = await store.read(entry_row("/@growth/@c1"))
    assert (leaf["parent"], leaf["name"], leaf["path"]) == ("growth", "table", "/home/growth/table")
    linked = await store.read(entry_row("/@other/@c1"))
    assert (linked["parent"], linked["name"], linked["path"]) == ("other", "copy", "/other/copy")
    # A rename moves the paths below it.
    await do(store, nuspace.cell.rename(nuspace.Cell.from_id("home"), "base"))
    assert (await store.read(entry_row("/@growth/@c1")))["path"] == "/base/growth/table"
    # Removed above: kept, marked removed, for the restore path.
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("growth")))
    assert (await store.read(entry_row("/@growth/@c1")))["removed"] is True
    assert (await store.read(entry_row("/@growth")))["removed"] is True
    assert (await store.read(entry_row("/@other/@c1")))["removed"] is False
    # No such entry, no such node, a malformed key: no row.
    for key in ("/@home/@c1", "/@nope", "/@nope/@c1", "growth", "", "/@a/@b/@c"):
        assert await store.read(entry_row(key)) is None, key


async def test_a_slot_falls_back_absent_or_failed_and_never_silent(store):
    """Absent for no plane, whatever the viewer; failed only for a slot the plane draws. Silent is the browser's."""
    await plane(store, "p1", classes=["web"])
    await plane(store, "off")
    await plane(store, "gone", classes=["web"])
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("gone")))
    await do(store, web.open_tab("s1"))
    await do(
        store,
        web.set_slots(
            "s1", ["a", "b", "c", "d"], {"a": "p1", "b": "off", "c": "gone", "d": "nope"}
        ),
    )
    slots = web.Conn.connections["s1"].slots

    async def said(slot):
        got = await store.read(fallback_of("s1", slot, await store.read(slots[slot].plane)))
        return (got["reason"], got["error"])

    assert await said("c") == ("absent", "")
    assert await said("d") == ("absent", "")
    # No run yet: nothing to say. The explorer slot never says more than absent.
    assert await said("a") == ("", "")
    assert await said("b") == ("", "")
    # A live run, its prog drawing or not: whether a PlaneRef came is the browser's to say.
    run = await run_of(store, "p1", by="nav")
    await do(store, slots["a"].run.set(run))
    attempt = await began(store, run)
    assert await said("a") == ("", "")
    # The run ended failed: the error in place.
    await do(store, nuspace.run.end(run, attempt, EXIT_FAILED, "boom"))
    assert await said("a") == ("failed", "boom")
    # Restarted in place: pending, nothing to say; ended ok with a child failed: failed.
    await do(store, nuspace.run.restart(run))
    assert await said("a") == ("", "")
    attempt = await began(store, run)
    child = await begin(store, run, "c1")
    await end(store, run, "c1", child, EXIT_FAILED, "cell down")
    assert await said("a") == ("", "")
    await do(store, nuspace.run.end(run, attempt, EXIT_OK))
    assert await said("a") == ("failed", "")
    # Forced to the explorer: it runs nothing and draws whatever the plane holds.
    await do(store, web.set_slots("s1", ["a"], {"a": "p1"}, {"a": "explorer"}))
    await do(store, slots["a"].run.set(run))
    assert await said("a") == ("", "")


async def test_a_trail_is_the_ids_above_whatever_the_sidebar_shows(store):
    await plane(store, "p1", "One", icon="lucide:book")
    await plane(store, "p2", "Two", parent="p1")
    await plane(store, "p3", "Three", parent="p2")
    # No tab, nothing expanded: the trail does not read the sidebar.
    assert await store.read(trail("p3")) == ["p1", "p2"]
    assert await store.read(trail("p1")) == []
    assert await store.read(trail("nope")) == []


async def test_transfer_targets_are_live_web_planes_and_not_system(store):
    await plane(store, "p1", "One", icon="lucide:book", classes=["web"])
    await plane(store, "p2", "Two", classes=["web"])
    # No ``web`` class: it does not draw itself, no target.
    await plane(store, "off")
    await plane(store, "gone", classes=["web"])
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("gone")))
    await store.run(ensure())
    for role in ("home", "settings", "search"):
        assert await store.read(Space.nodes[Web.roles[role]].system) is True
    # Newest first, one page, its cursor ``""``: there are no more.
    assert await store.read(targets()) == {
        "items": [
            {"id": "p2", "title": "Two", "icon": DEFAULT_ICON},
            {"id": "p1", "title": "One", "icon": "lucide:book"},
        ],
        "cursor": "",
    }


async def test_targets_page_by_cursor_and_a_page_may_hold_none(store, monkeypatch):
    """A page reads a fixed count of planes whatever the space holds; the picker asks on past the cursor."""
    from nuspace.web.ops import info as web_info

    monkeypatch.setattr(web_info, "TARGETS_PAGE", 2)
    for pid in ("a", "b", "c", "d", "e"):
        await plane(store, pid, pid.upper(), classes=["web"] if pid != "d" else [])
    first = await store.read(web_info.targets())
    assert first == {"items": [{"id": "e", "title": "E", "icon": DEFAULT_ICON}], "cursor": "d"}
    second = await store.read(web_info.targets("d"))
    assert [i["id"] for i in second["items"]] == ["c", "b"]
    third = await store.read(web_info.targets(second["cursor"]))
    assert [i["id"] for i in third["items"]] == ["a"]
    assert third["cursor"] == ""


def test_slash_entries_ship_tags():
    entries = slash_entries(CELLS)
    assert entries[0]["name"] == TEXT
    assert entries[0]["tags"] == ["default-for-prose"]
    assert "classes" not in entries[0]


async def run_of(store, cell, *, env=UNSET, by=""):
    """A run of ``cell`` added by hand, as nav adds one: its id."""
    return await store.made(
        nuspace.atomic(nuspace.run.add(nuspace.Cell.from_id(cell), env=env, by=by, into=MADE))
    )


async def began(store, run):
    """A new attempt of Run ``run`` under its token, as its body begins one: its id, ``""`` when refused."""
    ran = Space.runs[run].token.fallback("")
    return await store.made(nuspace.atomic(nuspace.run.begin(run, version=1, ran=ran, into=MADE)))


async def kid(store, run, cell):
    """The child Run of ``cell`` under ``run``, made when there is none: its id."""
    return await store.made(nuspace.atomic(nuspace.run.ensure_child(run, cell, into=MADE)))


async def begin(store, run, cell):
    """An attempt of ``cell``'s child Run under ``run`` begun, as ``cell_body`` begins one: its id."""
    return await began(store, await kid(store, run, cell))


async def end(store, run, cell, attempt, exit, error=""):
    await do(store, nuspace.run.end(await kid(store, run, cell), attempt, exit, error))


def at(run, *cells):
    """A run address, as the browser spells it."""
    return ADDRESS_SEP.join((run, *cells))


async def test_a_cells_row_reads_its_own_run_under_the_slots(store):
    cells = ("c1", "c2", "c3", "c4", "c5")
    await plane(store, "p1")
    for c in cells:
        await do(store, fixed.cell("p1", "x = 1", id=c, fabrics=[]))

    async def states():
        return {c: await store.read(run_row(at(run, c))) for c in cells}

    # A run asked, not started: no child Run yet reads starting, with no id.
    run = await run_of(store, "p1")
    got = await states()
    assert {s["state"] for s in got.values()} == {"starting"}
    assert got["c1"] == {
        "id": "",
        "node": "c1",
        "entry": "/@p1/@c1",
        "state": "starting",
        "error": "",
        "started": None,
        "ended": None,
    }
    top = await began(store, run)
    made = {c: await begin(store, run, c) for c in ("c1", "c2", "c3")}
    await end(store, run, "c3", made["c3"], EXIT_FAILED, "boom")
    got = await states()
    assert got["c1"]["state"] == "running" and got["c1"]["started"] > 0
    assert got["c1"]["id"] == await store.read(nuspace.run.child_of(run, "c1"))
    assert got["c3"]["state"] == "failed" and got["c3"]["error"] == "boom"
    assert got["c4"]["state"] == "starting" and got["c4"]["id"] == ""
    assert got["c1"]["error"] == ""
    await end(store, run, "c1", made["c1"], EXIT_OK)
    await end(store, run, "c2", made["c2"], EXIT_INTERRUPTED)
    got = await states()
    assert got["c1"]["state"] == "idle" and got["c2"]["state"] == "stopped"
    # Every asked end reads stopped; lost (a crashed kernel's) reads failed.
    for exit, state in (
        (EXIT_KILLED, "stopped"),
        (EXIT_CANCELLED, "stopped"),
        (EXIT_REVOKED, "stopped"),
        (EXIT_LOST, "failed"),
    ):
        attempt = await begin(store, run, "c5")
        await end(store, run, "c5", attempt, exit)
        assert (await states())["c5"]["state"] == state, exit
    # A Run made before the cell started (a restart asked early) reads starting.
    await kid(store, run, "c4")
    assert (await states())["c4"]["state"] == "starting"
    # The run over: a cell its prog never began reads idle; the run, ok with a
    # child failed, reads failed.
    await do(store, nuspace.run.end(run, top, EXIT_OK))
    got = await states()
    assert got["c4"]["state"] == "idle"
    assert (await store.read(run_row(run)))["state"] == "failed"


async def test_a_run_row_is_the_run_its_address_names(store):
    """An address is a Run, ``<run> › <cell>`` its child: two runs of one entry are two addresses."""
    await plane(store, "p1")
    await plane(store, "p2", parent="p1")
    await do(store, fixed.cell("p1", "x = 1", id="c1", fabrics=[]))
    await do(store, fixed.cell("p2", "x = 1", id="x", fabrics=[]))
    one = await run_of(store, "p1")
    two = await run_of(store, "p1")
    assert one != two
    got = await store.read(run_row(one))
    assert got == {
        "id": one,
        "node": "p1",
        "entry": "/@p1",
        "state": "starting",
        "error": "",
        "started": None,
        "ended": None,
    }
    top = await began(store, one)
    attempt = await begin(store, one, "c1")
    cell = await store.read(run_row(at(one, "c1")))
    mine = await store.read(nuspace.run.child_of(one, "c1"))
    assert (cell["id"], cell["node"], cell["entry"]) == (mine, "c1", "/@p1/@c1")
    assert cell["state"] == "running" and cell["started"] > 0 and cell["ended"] is None
    assert (await store.read(run_row(one)))["state"] == "running"
    assert await store.read(run_at(at(one, "c1"))) == mine
    # The same cell in the other run is its own address, its own state.
    assert (await store.read(run_row(at(two, "c1"))))["state"] == "starting"
    # Nested: one hop a level, by each parent's children.
    assert (await store.read(run_row(at(one, "p2", "x"))))["state"] == "idle"
    mid = await kid(store, one, "p2")
    await began(store, mid)
    assert (await store.read(run_row(at(one, "p2", "x"))))["state"] == "starting"
    await begin(store, mid, "x")
    deep = await store.read(run_row(at(one, "p2", "x")))
    assert deep["id"] == await store.read(nuspace.run.child_of(mid, "x"))
    assert (deep["state"], deep["entry"]) == ("running", "/@p2/@x")
    await end(store, one, "c1", attempt, EXIT_FAILED, "boom")
    cell = await store.read(run_row(at(one, "c1")))
    assert (cell["state"], cell["error"]) == ("failed", "boom") and cell["ended"] > 0
    await do(store, nuspace.run.end(one, top, EXIT_FAILED, "plane down"))
    got = await store.read(run_row(one))
    assert (got["state"], got["error"]) == ("failed", "plane down") and got["ended"] > 0
    # A restart in flight reads starting, the same Run.
    await do(store, nuspace.run.restart(one))
    got = await store.read(run_row(one))
    assert (got["id"], got["state"]) == (one, "starting")
    # No such run, an empty address: no row.
    for key in ("nope", at("nope", "c1"), ""):
        assert await store.read(run_row(key)) is None, key


async def test_plane_info_reads_the_row_and_the_slots_run(store):
    await plane(store, "p1", spec="testing.plain", classes=["board"])
    await plane(store, "p2", parent="p1")
    for c in ("c1", "c2"):
        await do(store, fixed.cell("p1", "x = 1", id=c, fabrics=[]))
    slot = web.Conn.connections["s1"].slots["x1"]

    # No listing held yet: no label.
    assert (await store.read(plane_info("s1", "x1", "p1")))["label"] == ""
    await store.run(scan(["testing"]))
    got = await store.read(plane_info("s1", "x1", "p1"))
    assert set(got) == {
        "plane_id",
        "spec",
        "label",
        "prog",
        "classes",
        "cells",
        "children",
        "created_at",
        "modified_at",
        "run",
    }
    assert got["plane_id"] == "p1" and got["spec"] == "testing.plain"
    assert got["label"] == "Plain" and got["cells"] == 2 and got["children"] == 1
    assert got["prog"] == PROG and got["classes"] == ["board"]
    assert got["created_at"] > 0 and got["run"]["id"] == ""

    run = await run_of(store, "p1", by="nav")
    await do(store, slot.run.set(run))
    last = (await store.read(plane_info("s1", "x1", "p1")))["run"]
    assert set(last) == {
        "id",
        "version",
        "by",
        "created_at",
        "started_at",
        "ended_at",
        "exit",
        "error",
    }
    assert last["id"] == run and last["by"] == "nav" and last["created_at"] > 0
    assert last["started_at"] == 0 and last["ended_at"] == 0 and last["exit"] == ""
    # Another slot on the same plane follows its own run: none here.
    assert (await store.read(plane_info("s1", "x2", "p1")))["run"]["id"] == ""

    # A listing scanned again without the spec: no label.
    await store.run(scan([]))
    assert (await store.read(plane_info("s1", "x1", "p1")))["label"] == ""


async def test_plane_facts_are_plane_info_with_no_slot_and_no_run(store):
    await plane(store, "p1", spec="testing.plain", classes=["board"])
    await plane(store, "p2", parent="p1")
    await do(store, fixed.cell("p1", "x = 1", id="c1", fabrics=[]))
    await store.run(scan(["testing"]))
    run = await run_of(store, "p1", by="nav")
    await do(store, web.Conn.connections["s1"].slots["x1"].run.set(run))

    facts = await store.read(plane_facts("p1"))
    info = await store.read(plane_info("s1", "x1", "p1"))
    assert set(facts) == {
        "plane_id",
        "spec",
        "label",
        "cells",
        "children",
        "created_at",
        "modified_at",
    }
    assert facts == {k: info[k] for k in facts}
    assert facts["label"] == "Plain" and facts["cells"] == 1 and facts["children"] == 1
    assert info["run"]["id"] == run


async def test_cell_info_reads_the_row_and_its_run_in_the_slot(store):
    await plane(store, "p1")
    await do(store, fixed.cell("p1", TEXT_SRC, spec=TEXT, id="c1", fabrics=["ui"]))
    await do(store, nuspace.cell.rename(nuspace.Cell.from_id("c1"), "intro"))
    slot = web.Conn.connections["s1"].slots["x1"]

    # No listing held yet: no label, no icon.
    bare = await store.read(cell_info("s1", "x1", "p1", "c1"))
    assert (bare["label"], bare["icon"]) == ("", "")
    await store.run(scan(["testing"]))
    # No slot in the tab: the row, and no run.
    got = await store.read(cell_info("s1", "x1", "p1", "c1"))
    assert got["cell_id"] == "c1" and got["name"] == "intro"
    assert got["spec"] == TEXT and got["label"] == "Text"
    assert got["version"] >= 1
    assert got["created_at"] > 0 and got["run"]["id"] == ""

    run = await run_of(store, "p1", by="nav")
    await do(store, slot.run.set(run))
    await began(store, run)
    attempt = await begin(store, run, "c1")
    await end(store, run, "c1", attempt, EXIT_FAILED, "boom")
    last = (await store.read(cell_info("s1", "x1", "p1", "c1")))["run"]
    mine = await store.read(nuspace.run.child_of(run, "c1"))
    assert last["id"] == mine and last["by"] == "nav" and last["version"] == 1
    assert last["exit"] == EXIT_FAILED and last["error"] == "boom"
    assert last["started_at"] > 0 and last["ended_at"] >= last["started_at"]
    # Another slot on the same plane: its own run, none here.
    assert (await store.read(cell_info("s1", "x2", "p1", "c1")))["run"]["id"] == ""

    # A listing scanned again without the spec: no label.
    await store.run(scan([]))
    assert (await store.read(cell_info("s1", "x1", "p1", "c1")))["label"] == ""


async def test_info_answers_a_plane_or_a_cell_as_asked(store):
    """One ``info`` for every surface: a plane with a slot, a plane without, a cell in its plane."""
    await plane(store, "p1", "One")
    await do(store, fixed.cell("p1", "x = 1", id="c1", name="one", fabrics=[]))
    await store.run(scan(["testing"]))
    facts = await store.read(info("s1", "", "p1", ""))
    assert facts == await store.read(plane_facts("p1"))
    slotted = await store.read(info("s1", "x1", "p1", "space"))
    assert slotted == await store.read(plane_info("s1", "x1", "p1"))
    cell = await store.read(info("s1", "x1", "c1", ""))
    assert cell == await store.read(cell_info("s1", "x1", "p1", "c1"))
    assert cell["name"] == "one"
    with pytest.raises(Missing):
        await store.read(info("s1", "", "nope", ""))


# --- A tab, live, over a fake session ----------------------------------------


class FakeSession(_FakeSession):
    """The shared fake session, with what these tests read off the toaster and the erases."""

    def erased(self, *path: str) -> bool:
        """Whether a ``remove`` went out for ``path``."""
        return any(f.op == "remove" and tuple(f.ref) == path for f in self.frames)

    def toasts(self) -> list[dict]:
        return [p for p in self._on_toast() if p.get("op") == "show"]

    def created(self) -> list[dict]:
        """What creates this tab sent made: ``{op, token, id, name}``, oldest first."""
        return [p for p in self._on_toast() if p.get("op") == "created"]

    def _on_toast(self) -> list[dict]:
        return [f.payload for f in self.frames if f.ref == ("toast",) and f.payload]

    def asked(self, event: str, token: str, **fields: object) -> None:
        """An ask on SpaceRef, answered under ``token``."""
        self.space_event(event, token=token, **fields)

    def create(self, token: str, **fields: object) -> None:
        """A SpaceRef ``create``, its answer under ``token``."""
        self.space_event("create", token=token, **fields)


# A tab compiles and validates its whole term before the first frame, which
# can take seconds on a loaded machine. Reactions after boot keep the short timeout.
BOOT_TIMEOUT = 30.0

#: For waits on several commits in a row, which a loaded machine stretches. Met early, it costs nothing.
SLOW = 10.0


async def _until(check, timeout: float = 3.0) -> None:
    deadline = asyncio.get_running_loop().time() + timeout
    while not check():
        assert asyncio.get_running_loop().time() < deadline, "timed out"
        await asyncio.sleep(0.01)


async def _until_store(store, read, timeout: float = 3.0) -> None:
    deadline = asyncio.get_running_loop().time() + timeout
    while not await store.read(read):
        assert asyncio.get_running_loop().time() < deadline, "timed out"
        await asyncio.sleep(0.02)


async def _tab(store, sid="s1"):
    """Tab ``sid`` booted over a fake session: the session and its task."""
    from nuspace.web.device.connection import connection

    session = FakeSession()
    ctx = store.ctx.bind(Session, session)
    task = asyncio.create_task(nu.arun(scan(["testing"]) >> connection(nu.Str(sid)), ctx))
    await _until(lambda: session.writes("tree.more"), BOOT_TIMEOUT)
    return session, task


async def _closed(task):
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)


async def test_a_tab_ships_its_menus_and_again_on_every_scan(store):
    session, task = await _tab(store)
    try:
        await _until(lambda: session.writes("set_cell_specs") and session.writes("set_registered"))
        menu = session.writes("set_cell_specs")[-1]
        assert menu["cell_specs"] == slash_entries(CELLS) != []
        assert next(f.ref for f in session.frames if f.payload is menu) == ("shell",)
        assert session.writes("set_registered")[-1]["registered"] == registered_entries(PLANES)

        # The reload chip scans again, for the same packages: the menus shipped again.
        shipped = len(session.writes("set_registered"))
        session.notify(("sidebar", "ops", "specs.reload"), {})
        await _until(lambda: len(session.writes("set_registered")) > shipped)
        assert session.writes("set_registered")[-1]["registered"] == registered_entries(PLANES)

        # A scan anywhere reaches every open tab: its menus, and its specs' labels.
        await store.run(scan([]))
        await _until(lambda: session.writes("set_cell_specs")[-1]["cell_specs"] == [])
        await _until(lambda: session.writes("set_registered")[-1]["registered"] == [])
    finally:
        await _closed(task)


async def test_tab_live(store):
    from nuspace.web.device.connection import connection

    await plane(store, "p1", "Notes", classes=["web"])
    await do(store, fixed.cell("p1", "x = 1", id="c1", name="one", fabrics=[]))
    session = FakeSession()
    ctx = store.ctx.bind(Session, session)
    task = asyncio.create_task(nu.arun(scan(["testing"]) >> connection(nu.Str("s1")), ctx))
    tabs = web.Conn.connections

    def nodes():
        return session.nodes()

    try:
        # Boot: the tab's row, the shell seeded, the tree shipped into the space store.
        await _until(lambda: session.writes("tree.more"), BOOT_TIMEOUT)
        assert session.frames[0].op == "remove"
        assert {f.ref for f in session.frames if f.op == "init"} >= {
            ("sidebar",),
            ("desks",),
            ("toast",),
            ("tray",),
            ("space",),
            ("shell",),
        }
        assert list(session.tree()) == ["space", "p1"]
        assert await store.read(nu.list(tabs["s1"].order)) == []
        # The tree carries ids: a row the browser shows, it watches.
        session.watch("nodes", "p1")
        session.watch("entries", "/@p1")
        await _until(lambda: "p1" in nodes() and "/@p1" in session.entries())

        # slots.open: the slots written, the slot's node and its plane's row shipped, a visit.
        session.open_slots("p1", params={"xp1": {"q": "x"}})
        await _until(lambda: session.slot("xp1", "set_slot"))
        held = session.held("xp1")
        assert (held["plane"], held["trail"], held["fallback"]) == ("p1", [], None)
        assert await store.read(nu.list(tabs["s1"].order)) == ["xp1"]
        assert await store.read(tabs["s1"].slots["xp1"].plane) == "p1"
        assert await store.read(tabs["s1"].slots["xp1"].params) == {"q": "x"}
        assert await store.read(nu.list(web.Web.recents)) == [[ROOT, "p1"]]
        assert nodes()["p1"]["classes"] == ["web"]
        # The plane draws itself: no explorer data on its slot.
        assert session.slot("xp1", "explorer.info") == []

        # The browser watches a cell's rows (its menu opened): they come, and only theirs.
        session.watch("nodes", "c1")
        session.watch("sources", "c1")
        session.watch("entries", "/@p1/@c1")
        await _until(lambda: "c1" in nodes() and "/@p1/@c1" in session.entries())
        await _until(lambda: "c1" in session.rows("sources"))
        assert session.entries()["/@p1/@c1"]["name"] == "one"
        assert session.rows("sources")["c1"]["source"] == "x = 1"
        watched = tabs["s1"].watched.entries
        assert sorted(await store.read(nu.list(watched.keys()))) == ["/@p1", "/@p1/@c1"]

        # NodeActions: a cell from a spec after c1, a starter cell before c1, each made
        # at its anchor in one commit; a move, a rename, an icon.
        session.create("t1", parent="p1", kind="cell", spec=TEXT, after="c1")
        await _until(lambda: len(session.created()) == 1)
        c2 = session.created()[-1]["id"]
        assert session.created()[-1] == {"op": "created", "token": "t1", "id": c2, "name": "text"}
        # Its classes are its install's: the starter alone gets ``web`` here.
        assert await store.read(Space.nodes[c2].classes) == ["prose"]
        assert await store.read(Space.nodes[c2].spec) == TEXT
        session.create("t2", parent="p1", kind="cell", before="c1")
        await _until(lambda: len(session.created()) == 2)
        c3 = session.created()[-1]["id"]
        assert await store.read(Space.nodes[c3].classes) == ["web"]
        assert await store.read(Space.nodes[c3].prog) == PROGRAM
        assert await store.read(nuspace.plane.children("p1")) == [c3, "c1", c2]
        session.space_event("move", id=c3, parent="p1", after=c2)
        await _until_store(
            store, nu.list(nuspace.plane.children("p1")) == nu.Literal(["c1", c2, c3])
        )
        session.space_event("rename", id="c1", parent="p1", name="first")
        await _until(lambda: session.entries()["/@p1/@c1"]["name"] == "first")
        session.space_event("set_icon", id="p1", icon="emoji:📓")
        await _until(lambda: nodes()["p1"]["icon"] == "emoji:📓")

        # ProgActions: a prog write reaches its source row, a class change its node row.
        session.space_event("set_prog", id="c1", source="y = 2")
        await _until(lambda: session.rows("sources")["c1"]["source"] == "y = 2")
        session.space_event("set_classes", id="c1", classes=["prose"])
        await _until(lambda: nodes()["c1"]["classes"] == ["prose"])

        # A rename of the slot's plane, from any surface, is the same event.
        session.space_event("rename", id="p1", parent="space", name="Notes-2")
        await _until(lambda: session.entries()["/@p1"]["name"] == "Notes-2")
        assert await store.read(entry(ROOT, "p1").name) == "Notes-2"

        # A plane made from a spec under p1, an expand loads it.
        session.create("t3", parent="p1", kind="plane", spec="testing.jobs", name="Two")
        await _until(lambda: len(session.created()) == 3)
        p2 = session.created()[-1]["id"]
        assert session.created()[-1]["name"] == "Two"
        # It hangs under a closed branch: not in the tree until p1 opens.
        assert p2 not in session.tree()
        session.notify(("sidebar", "ops", "plane.expand"), {"plane_id": "p1"})
        await _until(lambda: p2 in session.tree())
        assert session.tree()["p1"]["children"] == [p2]
        session.watch("nodes", p2)
        await _until(lambda: session.tree()[p2].get("spec") == "testing.jobs")
        # A row's menu asks for its plane's facts: no slot, no run.
        session.asked("info", "i1", id="p1")
        await _until(lambda: "i1" in session.answers())
        got = session.answers()["i1"]
        assert got["plane_id"] == "p1" and got["children"] == 1
        assert "run" not in got and "prog" not in got
        # A cell's menu asks with its slot: its run there.
        session.asked("info", "i2", id="c1", parent="p1", slot="xp1")
        await _until(lambda: "i2" in session.answers())
        assert session.answers()["i2"]["name"] == "first"
        assert session.answers()["i2"]["run"]["id"] == ""
        session.space_event("move", id=p2, parent="p1")
        session.space_event("transfer", id=p2, parent="p1", to="space", before="p1")
        await _until(lambda: session.tree()["space"]["children"] == [p2, "p1"])
        assert await store.read(parent_of(p2)) == ROOT
        session.space_event("remove", ids=[p2], parent="space")
        await _until(lambda: p2 not in session.tree())
        # A key let go: its arm goes, a later write ships nothing.
        session.watch("sources", "c1", on=False)
        await _until_store(store, tabs["s1"].watched.sources.contains("c1").not_())
        await asyncio.sleep(0.3)
        shipped = len(session.writes("set_rows"))
        await do(store, nuspace.cell.set_prog("c1", "x = 9"))
        await asyncio.sleep(0.4)
        assert len(session.writes("set_rows")) == shipped
        assert session.toasts() == []
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    # Every way out drops the tab, its watches with it.
    assert await store.read(tabs.contains("s1")) is False


async def test_a_slot_is_its_own_node(store):
    """Each slot ships its own node, a delete turns it absent, a close erases its node and its ui."""
    await plane(store, "p1", "One")
    await plane(store, "p2", "Two")
    session, task = await _tab(store)
    try:
        session.open_slots("p1", "p2")
        await _until(lambda: session.slot("xp1", "set_slot") and session.slot("xp2", "set_slot"))
        assert session.held("xp2")["trail"] == []

        # A delete from anywhere: the plane goes, its slot is told it is absent.
        session.space_event("remove", ids=["p2"], parent="space")
        await _until(lambda: (session.held("xp2")["fallback"] or {}).get("reason") == "absent")
        assert await store.read(entry(ROOT, "p2").removed_at.exists()) is True
        assert session.held("xp1")["fallback"] is None

        # Closed: its node and what it drew erased, the other slot's kept.
        session.open_slots("p1")
        await _until(lambda: session.erased("shell", "slots", "xp2"))
        assert session.erased("shell", "ui", "xp2")
        assert not session.erased("shell", "slots", "xp1")
        assert session.toasts() == []
    finally:
        await _closed(task)


async def test_one_plane_in_two_slots_of_one_tab(store):
    """Two slots on one plane: each its own node, params, restart and close."""
    await plane(store, "p1", "One", classes=["web"])
    await do(store, fixed.cell("p1", PROGRAM, id="c1", fabrics=["ui"]))
    session, task = await _tab(store)
    slot = web.Conn.connections["s1"].slots
    try:
        session.open_slots(
            left="p1", right="p1", params={"left": {"id": "1"}, "right": {"id": "2"}}
        )
        await _until(lambda: session.slot("left", "set_slot") and session.slot("right", "set_slot"))
        assert await store.read(slot["left"].params) == {"id": "1"}
        assert await store.read(slot["right"].params) == {"id": "2"}
        assert await store.read(slot["left"].plane) == await store.read(slot["right"].plane)
        # One visit for the plane.
        assert await store.read(nu.list(web.Web.recents)) == [[ROOT, "p1"]]
        # A restart asked on one slot is that slot's.
        session.shell_event("slot.restart", slot="left")
        await _until_store(store, slot["left"].restart != "")
        assert await store.read(slot["right"].restart) == ""

        # Closing one erases its node and its ui only.
        session.open_slots(right="p1", params={"right": {"id": "2"}})
        await _until(lambda: session.erased("shell", "slots", "left"))
        assert session.erased("shell", "ui", "left")
        assert not session.erased("shell", "slots", "right")
        assert not session.erased("shell", "ui", "right")
        assert await store.read(nu.list(web.Conn.connections["s1"].order)) == ["right"]
        assert session.toasts() == []
    finally:
        await _closed(task)


async def test_an_explorer_slot_gets_its_plane_info_and_cells_and_no_run(store):
    """A plane without the ``web`` class: the explorer draws it, pushed its info, and it runs nothing."""
    await plane(store, "off", "Off", spec="testing.plain")
    await do(store, fixed.cell("off", "x = 1", id="c1", name="one", fabrics=[]))
    session, task = await _tab(store)

    def explorer():
        return session.held("xoff").get("explorer")

    try:
        session.open_slots("off")
        await _until(explorer)
        info = explorer()
        assert info["plane_id"] == "off" and info["label"] == "Plain"
        # The counts the ops keep; the cards are ids, each a CellFrame the browser shows.
        assert info["cells"] == 1 and info["children"] == 0
        await _until(lambda: session.held("xoff")["cards"] == ["c1"])
        assert session.held("xoff")["more"] is False
        assert info["run"]["id"] == ""
        session.watch("sources", "c1")
        session.watch("entries", "/@off/@c1")
        session.watch("nodes", "off")
        await _until(lambda: session.rows("sources").get("c1", {}).get("source") == "x = 1")
        await _until(lambda: "/@off/@c1" in session.entries())
        assert session.entries()["/@off/@c1"]["name"] == "one"
        # A cell added ships one id; a plane inside it moves the counts, never the cards.
        await do(store, fixed.cell("off", "y = 1", id="c2", fabrics=[]))
        await _until(lambda: session.held("xoff")["cards"] == ["c1", "c2"])
        assert session.slot("xoff", "explorer.insert")[-1]["ids"] == ["c2"]
        await _until(lambda: explorer()["cells"] == 2)
        await plane(store, "kid", parent="off")
        await _until(lambda: explorer()["children"] == 1)
        assert session.held("xoff")["cards"] == ["c1", "c2"]
        # A card's prog edit reaches it through its watched row, not the window.
        await do(store, nuspace.cell.set_prog("c1", "x = 2"))
        await _until(lambda: session.rows("sources")["c1"]["source"] == "x = 2")
        # The plane's own row rides the space store: its classes tell the browser the viewer.
        await _until(lambda: "off" in session.nodes())
        assert session.nodes()["off"]["classes"] == []
        assert session.held("xoff")["fallback"] is None
        assert await store.read(web.Conn.connections["s1"].slots["xoff"].run) == ""
        # Forced to the explorer, a plane that draws itself is explored too.
        await plane(store, "drawn", "Drawn", classes=["web"])
        listed = [
            {"slot": "xoff", "plane": "off", "params": {}, "viewer": ""},
            {"slot": "xd", "plane": "drawn", "params": {}, "viewer": "explorer"},
        ]
        session.shell_event("slots.open", slots=listed)
        await _until(lambda: session.held("xd").get("explorer"))
        assert await store.read(web.Conn.connections["s1"].slots["xd"].viewer) == "explorer"
        assert session.toasts() == []
    finally:
        await _closed(task)


async def test_the_explorer_window_pages_flips_more_and_drops_a_removed_card(store, monkeypatch):
    """A window of two cards: a page grows it, ``more`` flips off, a card removed inside it is one remove."""
    import nuspace.web.drivers.explorer as explorer_driver
    import nuspace.web.ops.slots as slot_ops

    monkeypatch.setattr(explorer_driver, "PAGE", 2)
    monkeypatch.setattr(slot_ops, "PAGE", 2)
    await plane(store, "win", "Win", spec="testing.plain")
    for c in ("w1", "w2", "w3"):
        await do(store, fixed.cell("win", "x = 1", id=c, fabrics=[]))
    session, task = await _tab(store)
    tabs = web.Conn.connections
    try:
        session.open_slots("win")
        await _until(lambda: session.held("xwin")["cards"] == ["w1", "w2"])
        await _until(lambda: session.held("xwin").get("more") is True)
        session.shell_event("explorer.page", slot="xwin")
        await _until(lambda: session.held("xwin")["cards"] == ["w1", "w2", "w3"])
        await _until(lambda: session.held("xwin").get("more") is False)
        assert await store.read(tabs["s1"].slots["xwin"].window) == 4
        # A card inside the window removed: one remove of that id, the rest kept.
        await do(store, nuspace.cell.remove(nuspace.Cell.from_id("w2")))
        await _until(lambda: session.held("xwin")["cards"] == ["w1", "w3"])
        assert session.slot("xwin", "explorer.remove")[-1]["ids"] == ["w2"]
        # The slot reused in place for another plane starts again from one page.
        await plane(store, "win2", "Win2", spec="testing.plain")
        listed = [{"slot": "xwin", "plane": "win2", "params": {}, "viewer": ""}]
        session.shell_event("slots.open", slots=listed)
        await _until_store(store, tabs["s1"].slots["xwin"].plane == "win2")
        assert await store.read(tabs["s1"].slots["xwin"].window) == 2
        assert session.toasts() == []
    finally:
        await _closed(task)


async def test_a_page_on_a_closed_branch_opens_it_with_one_page(store):
    await plane(store, "p1", "One")
    await do(store, web.open_tab("pg"))
    expanded = web.Conn.connections["pg"].expanded
    await do(store, web.page_branch("pg", "p1"))
    assert await store.read(expanded["p1"]) == PAGE
    await do(store, web.page_branch("pg", "p1"))
    assert await store.read(expanded["p1"]) == 2 * PAGE
    # Root's branch is always open: its first page reads one page already.
    await do(store, web.page_branch("pg", ROOT))
    assert await store.read(expanded[ROOT]) == 2 * PAGE
    await do(store, web.close_tab("pg"))


async def test_a_slot_listed_with_no_row_draws_nothing_and_says_nothing(store, capsys):
    """A slot closed as its arm starts (the tab went) has no row to read a plane from: no node, no report."""
    session, task = await _tab(store)
    try:
        capsys.readouterr()
        # The arm's key without its row, as the arm of a slot just closed finds it.
        await do(store, web.Conn.connections["s1"].order.set(["ghost"]))
        await asyncio.sleep(0.5)
        assert "nuspace web slot" not in capsys.readouterr().out
        assert not [f for f in session.frames if f.ref[:3] == ("shell", "slots", "ghost")]
    finally:
        await _closed(task)


async def test_a_url_asked_is_resolved_on_the_shell(store):
    """``url.resolve``: a path URL, a permalink with a path, and a URL naming nothing, each answered once."""
    await plane(store, "a", "A")
    await plane(store, "b", "B", parent="a")
    session, task = await _tab(store)

    def answers():
        return {w["url"]: w["id"] for w in session.writes("set_resolved")}

    try:
        for url in ("/c/A/B", "/c/@a/B", "/c/A/Nope"):
            session.shell_event("url.resolve", url=url)
        await _until(lambda: len(answers()) == 3)
        assert answers() == {"/c/A/B": "b", "/c/@a/B": "b", "/c/A/Nope": ""}
        assert len(session.writes("set_resolved")) == 3
        assert len(session.writes("set_resolved", ("shell",))) == 3
        assert session.toasts() == []
    finally:
        await _closed(task)


async def test_targets_are_asked_and_a_transfer_is_one_core_op(store):
    """``targets`` is answered once under its token; ``transfer`` moves the cell, a refusal toasts."""
    await plane(store, "p1", "One", classes=["web"])
    await plane(store, "p2", "Two", classes=["web"])
    await do(store, fixed.cell("p1", "x = 1", id="c1", fabrics=[]))
    await do(store, fixed.cell("p1", "x = 2", id="c2", fabrics=[]))
    await do(store, fixed.cell("p2", "y = 1", id="d1", fabrics=[]))
    session, task = await _tab(store)

    def kids(p):
        return nu.list(nuspace.plane.children(p))

    try:
        # Nothing ships the targets until a surface asks: then once, under its token.
        assert session.answers() == {}
        session.asked("targets", "k1")
        await _until(lambda: "k1" in session.answers())
        # A page, newest first, and its cursor: ``""``, nothing more to ask.
        assert [t["id"] for t in session.answers()["k1"]["items"]] == ["p2", "p1"]
        assert session.answers()["k1"]["cursor"] == ""
        # No anchor: the end of the target. An anchor there: before it.
        session.space_event("transfer", id="c1", parent="p1", to="p2")
        await _until_store(store, kids("p2") == nu.Literal(["d1", "c1"]))
        session.space_event("transfer", id="c2", parent="p1", to="p2", before="d1")
        await _until_store(store, kids("p2") == nu.Literal(["c2", "d1", "c1"]))
        assert await store.read(parent_of("c2")) == "p2"
        # Its own plane is refused, and toasts.
        session.space_event("transfer", id="d1", parent="p2", to="p2")
        await _until(lambda: session.toasts())
        assert session.toasts()[-1]["type"] == "Refused"
        # Asked again: fresh, each under its own token.
        await do(store, nuspace.cell.rename(nuspace.Cell.from_id("p1"), "Uno"))
        session.asked("targets", "k2")
        await _until(lambda: "k2" in session.answers())
        assert session.answers()["k2"]["items"][-1]["title"] == "Uno"
        assert len([f for f in session.frames if f.op == "answer"]) == 2
    finally:
        await _closed(task)


async def test_a_deep_plane_opened_reveals_its_path_in_that_tab_only(store):
    """Opening a plane under closed branches opens them for the tab: the tree reships with its row."""
    await plane(store, "a", "A")
    await plane(store, "b", "B", parent="a")
    await plane(store, "c", "C", parent="b")
    await plane(store, "d", "D", parent="c")
    await plane(store, "e", "E", parent="d")
    await do(store, web.open_tab("s2"))
    session, task = await _tab(store)
    tabs = web.Conn.connections
    try:
        assert list(session.tree()) == ["space", "a"]
        session.open_slots("d")
        await _until(lambda: "d" in session.tree())
        session.watch("entries", "/@b", "/@c", "/@d")
        await _until(lambda: {"/@b", "/@c", "/@d"} <= set(session.entries()))
        tree = session.tree()
        assert [tree[p]["parent"] for p in ("b", "c", "d")] == ["a", "b", "c"]
        # The plane's own branch stays closed: its child ships no row.
        assert "e" not in tree
        assert tree["d"]["children"] == []
        assert session.held("xd")["trail"] == ["a", "b", "c"]
        assert await store.read(tabs["s1"].expanded.extract()) == {
            "a": PAGE,
            "b": PAGE,
            "c": PAGE,
        }
        # Another tab's folds are its own.
        assert await store.read(tabs["s2"].expanded.extract()) == {}
    finally:
        await _closed(task)


async def test_a_slot_closed_and_reopened_at_once_is_shipped_again(store):
    """The browser drops a closed slot's node at once: a reopen gets its node again.

    The close and the reopen go back to back, before the server settles, so
    the tab's slot order may read the same before and after.
    """
    await plane(store, "p1", "One")
    await plane(store, "p2", "Two")
    session, task = await _tab(store)
    try:
        session.open_slots("p1", "p2")
        await _until(lambda: session.slot("xp1", "set_slot"))
        await asyncio.sleep(0.3)
        heads = len(session.slot("xp1", "set_slot"))
        session.open_slots("p2")
        session.open_slots("p1", "p2")
        await _until(lambda: len(session.slot("xp1", "set_slot")) > heads)
        # Whatever erase went out for p1's slot went before its new head.
        last_erase = max(
            (
                i
                for i, f in enumerate(session.frames)
                if f.op == "remove" and tuple(f.ref) == ("shell", "slots", "xp1")
            ),
            default=-1,
        )
        last_head = max(
            i
            for i, f in enumerate(session.frames)
            if isinstance(f.payload, dict)
            and f.payload.get("op") == "set_slot"
            and tuple(f.ref) == ("shell", "slots", "xp1")
        )
        assert last_erase < last_head
    finally:
        await _closed(task)


async def test_undo_is_a_space_restore(store):
    """The Undo of a delete toast is SpaceRef's ``restore``: plane or cells back, a refusal toasts."""
    await plane(store, "p1", "One")
    await plane(store, "p2", "Two")
    await store.run(
        nuspace.atomic(
            fixed.cell("p1", "s", id="a")
            >> fixed.cell("p1", "s", id="b")
            >> fixed.cell("p1", "s", id="c")
        )
    )
    session, task = await _tab(store)
    try:
        session.space_event("remove", ids=["p2"], parent="space")
        await _until(lambda: "p2" not in session.tree())
        session.space_event("restore", ids=["p2"], parent="space")
        await _until(lambda: "p2" in session.tree())
        assert await store.read(nuspace.cell.exists(nuspace.Cell.from_id("p2"))) is True

        # Several cells in one commit, each back where it was.
        session.space_event("remove", ids=["a", "b"], parent="p1")
        cells = nu.list(nuspace.plane.children("p1"))
        await _until_store(store, cells == nu.Literal(["c"]))
        session.space_event("restore", ids=["b", "a"], parent="p1")
        await _until_store(store, cells == nu.Literal(["a", "b", "c"]))
        assert session.toasts() == []

        # Not removed: refused, told, and none of the batch restored.
        session.space_event("remove", ids=["a"], parent="p1")
        await _until_store(store, cells == nu.Literal(["b", "c"]))
        session.space_event("restore", ids=["a", "c"], parent="p1")
        await _until(lambda: session.toasts())
        assert session.toasts()[-1]["type"] == "Refused"
        assert await store.read(cells) == ["b", "c"]
    finally:
        await _closed(task)


async def test_a_failed_event_toasts_its_type_and_message(store):
    await plane(store, "p1", "One")
    await store.run(ensure())
    session, task = await _tab(store)
    try:
        # A refused op: home is a system plane.
        home = await store.read(Web.roles["home"])
        session.space_event("remove", ids=[home], parent="space")
        await _until(lambda: session.toasts())
        (shown,) = session.toasts()
        assert shown["op"] == "show" and shown["type"] == "Refused"
        assert "system plane" in shown["message"]
        # A plane made under a name taken: Exists. The arm kept listening.
        session.create("t1", parent="space", kind="plane", spec="testing.jobs", name="One")
        await _until(lambda: len(session.toasts()) == 2)
        assert session.toasts()[-1]["type"] == "Exists"
        # Every plane is made from a spec: none named is Missing.
        session.create("t2", parent="space", kind="plane")
        await _until(lambda: len(session.toasts()) == 3)
        assert session.toasts()[-1]["type"] == "Missing"
        # A malformed event raises and toasts like any other failure.
        session.space_event("rename", id="p1", parent="space")
        await _until(lambda: len(session.toasts()) == 4)
        assert session.toasts()[-1]["type"] == "ValueError"
        assert "'name'" in session.toasts()[-1]["message"]
        session.create("t3", parent="space", kind="thing")
        await _until(lambda: len(session.toasts()) == 5)
        assert session.toasts()[-1]["type"] == "ValueError"
        # A cell restart for a cell on no plane of this slot.
        session.open_slots("p1")
        await _until(lambda: session.slot("xp1", "set_slot"))
        await plane(store, "p2", "Two")
        await do(store, fixed.cell("p2", "x = 1", id="other", fabrics=[]))
        session.space_event("restart", slot="xp1", id="other")
        await _until(lambda: len(session.toasts()) == 6)
        assert session.toasts()[-1]["type"] == "Missing"
        # Opening a plane that never lands: told it is absent after the wait, no toast.
        session.open_slots("ghost")
        await _until(lambda: session.held("xghost")["fallback"], timeout=6.0)
        assert session.held("xghost")["fallback"] == {"reason": "absent", "error": ""}
        # The tab still works.
        heads = len(session.slot("xp1", "set_slot"))
        session.open_slots("p1")
        await _until(lambda: len(session.slot("xp1", "set_slot")) > heads)
        assert len(session.toasts()) == 6
    finally:
        await _closed(task)


async def test_a_plane_opened_before_it_lands_is_waited_for(store, monkeypatch):
    """The browser opens a plane while its create is in flight: the slot is waited for, then shipped."""
    from nuspace.web.device import connection

    # Room for the commit to land well past the wait's early looks.
    monkeypatch.setattr(connection, "OPEN_WAIT", 8.0)
    session, task = await _tab(store)
    try:
        session.open_slots("late")
        # Past the wait's early looks: what lands from here on is heard.
        await asyncio.sleep(1.5)
        await do(store, fixed.plane(ROOT, PROG, id="late", name="Late"))
        order = web.Conn.connections["s1"].order
        await _until_store(store, nu.list(order) == nu.Literal(["xlate"]))
        await _until(lambda: session.slot("xlate", "set_slot"))
        session.watch("entries", "/@late")
        await _until(lambda: session.entries().get("/@late", {}).get("name") == "Late")
        assert session.toasts() == []
    finally:
        await _closed(task)


async def test_a_watched_run_follows_its_children_and_a_removed_entry_drops(store):
    """A run's row and one cell's Run under it move as they do; an entry gone from its plane drops."""
    await plane(store, "p1", "One", classes=["web"])
    await do(store, fixed.cell("p1", "x = 1", id="c1", fabrics=[]))
    await do(store, fixed.cell("p1", "x = 1", id="c2", fabrics=[]))
    session, task = await _tab(store)
    slot = web.Conn.connections["s1"].slots["xp1"]

    def state(key):
        return session.runs().get(key, {}).get("state")

    try:
        session.open_slots("p1")
        await _until(lambda: session.slot("xp1", "set_slot"))
        # The slot's run, recorded as nav records it: the browser watches it and c1's Run under it.
        run = await run_of(store, "p1", by="nav")
        cell = at(run, "c1")
        await do(store, slot.run.set(run))
        session.watch("runs", run, cell)
        session.watch("entries", "/@p1/@c2", "/@p1/@nope")
        await _until(lambda: state(run) == "starting" and state(cell) == "starting")
        assert session.runs()[cell]["entry"] == "/@p1/@c1"
        # A key naming nothing is dropped at once.
        await _until(lambda: "/@p1/@nope" in session.dropped("entries"))
        top = await began(store, run)
        # The cell's Run made after the watch: the row re-points by itself.
        attempt = await begin(store, run, "c1")
        await _until(lambda: state(cell) == "running" and state(run) == "running")
        await end(store, run, "c1", attempt, EXIT_FAILED, "boom")
        await _until(lambda: state(cell) == "failed")
        assert session.runs()[cell]["error"] == "boom"
        # The run over: its row and the slot's fallback say why.
        await do(store, nuspace.run.end(run, top, EXIT_FAILED, "plane down"))
        await _until(lambda: state(run) == "failed")
        assert session.runs()[run]["error"] == "plane down"
        await _until(lambda: (session.held("xp1")["fallback"] or {}).get("reason") == "failed")
        # Removed from the plane: its entry is marked, then, gone, dropped.
        await _until(lambda: "/@p1/@c2" in session.entries())
        await do(store, nuspace.cell.remove(nuspace.Cell.from_id("c2")))
        await _until(lambda: session.entries()["/@p1/@c2"]["removed"] is True)
        session.watch("entries", "/@p1/@c1")
        await _until(lambda: "/@p1/@c1" in session.entries())
        await plane(store, "p9", "Nine")
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("c1"), "p9"))
        await _until(lambda: "/@p1/@c1" in session.dropped("entries"))
        assert session.toasts() == []
    finally:
        await _closed(task)


async def test_watches_go_with_their_tab_and_a_reconnect_sends_them_again(store):
    """A tab closed takes its watches; a new session that watches again gets the rows again."""
    await plane(store, "p1", "One")
    tabs = web.Conn.connections
    session, task = await _tab(store)
    try:
        session.watch("nodes", "p1")
        session.watch("entries", "/@p1")
        await _until(lambda: "p1" in session.nodes() and "/@p1" in session.entries())
        # A resend is one key; a malformed watch toasts and holds nothing.
        session.watch("nodes", "p1")
        session.space_event("watch", table="nope", key="p1", on=True)
        await _until(lambda: session.toasts())
        assert await store.read(nu.list(tabs["s1"].watched.nodes.keys())) == ["p1"]
    finally:
        await _closed(task)
    assert await store.read(tabs.contains("s1")) is False
    again, task = await _tab(store)
    try:
        assert await store.read(tabs["s1"].watched.extract()) == {
            "nodes": {},
            "sources": {},
            "entries": {},
            "runs": {},
        }
        again.watch("nodes", "p1")
        again.watch("entries", "/@p1")
        await _until(lambda: "p1" in again.nodes() and "/@p1" in again.entries())
    finally:
        await _closed(task)


async def test_a_tray_command_reaches_its_tab(store):
    """``web.tray(sid)``: asked from anywhere through the store, sent to that tab's tray once."""
    await plane(store, "p1", "One")
    session, task = await _tab(store)
    other, other_task = await _tab(store, "s2")
    try:
        await do(store, web.tray("s1").open("p1", "side"))
        await do(store, web.tray("s1").close("p1"))

        def sent(s):
            return [(f.op, f.payload) for f in s.frames if f.ref == ("tray",) and f.op != "init"]

        await _until(lambda: len(sent(session)) == 2)
        assert sent(session) == [
            ("open", {"plane": "p1", "mode": "side"}),
            ("close", {"plane": "p1"}),
        ]
        await _until_store(store, web.Conn.connections["s1"].tray.len() == 0)
        assert sent(other) == []
    finally:
        await _closed(task)
        await _closed(other_task)


class _Gone:
    async def run_intake(self) -> None:
        return None


class _Leaving(nustd.ws_server.WebServer):
    """A server whose ``gone`` tab closes between the fold's read and its arm's start."""

    def __init__(self) -> None:
        super().__init__(session_cls=_Gone)

    def live_ids(self) -> list[str]:
        ids = super().live_ids()
        # The endpoint's close, landing right after the pass read the book.
        if self._connections.pop("gone", None) is not None:
            self._channel.emit("gone")
        return ids

    def connect(self, sid: str) -> None:
        self._connections[sid] = _Connection(_Gone())
        self._channel.emit(sid)


class _Ran(nu.Shape):
    log = nu.mem.ListRef.slot(object)


async def test_a_tab_gone_before_its_arm_starts_leaves_the_fold_running():
    """A socket that closes right after its handshake is a no-op arm: web and the other tabs go on."""
    from nuspace.web.device.server import tab_arm

    server = _Leaving()
    server.connect("gone")
    server.connect("live")
    data: dict = {"log": []}
    ctx = nu.Context().bind(nustd.ws_server.WebServer, server).bind(dict, data, _Ran)
    fold = nustd.ws_server.sessions_fold(lambda tab: tab_arm(tab, _Ran.log.append(SessionId.sid)))
    task = asyncio.ensure_future(nu.arun(fold, ctx))

    def ran(*tabs):
        if task.done():
            task.result()  # an ended fold says why
        return data["log"] == list(tabs)

    try:
        await _until(lambda: ran("live"))
        # The fold still serves: a tab opened after the miss gets its arm.
        server.connect("later")
        await _until(lambda: ran("live", "later"))
    finally:
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task


async def test_a_refused_rename_or_icon_reships_the_true_row(store):
    """The browser shows the edit before the answer: refused, the true row puts it right, and it toasts."""
    await plane(store, "p1", "One")
    await plane(store, "p2", "Two")
    session, task = await _tab(store)
    try:
        # Not watched, the rows are put right all the same.
        rows = len(session.writes("set_rows"))
        session.space_event("rename", id="p2", parent="space", name="One")
        await _until(lambda: session.toasts())
        entry_p2 = await store.read(entry_row("/@p2"))
        assert entry_p2["name"] == "Two"
        assert session.writes("set_rows")[rows:] == [
            {"op": "set_rows", "table": "entries", "rows": {"/@p2": entry_p2}}
        ]
        rows = len(session.writes("set_rows"))
        session.space_event("set_icon", id="p1", icon="not an icon")
        await _until(lambda: len(session.toasts()) == 2)
        node_p1 = await store.read(node_row("p1"))
        assert node_p1["icon"] == DEFAULT_ICON
        assert session.writes("set_rows")[rows:] == [
            {"op": "set_rows", "table": "nodes", "rows": {"p1": node_p1}}
        ]
    finally:
        await _closed(task)


async def test_a_branch_opens_with_a_page_and_pages_on_ask(store, monkeypatch):
    """A branch shows a window of its child planes, says when there are more, and grows a page on ask."""
    from nuspace.web.drivers import sidebar as sidebar_driver

    monkeypatch.setattr(sidebar_driver, "PAGE", 2)
    for i in range(5):
        await plane(store, f"k{i}", f"K{i}")
    session, task = await _tab(store)
    try:
        await _until(lambda: session.planes().get("space") == ["k0", "k1"])
        assert session.more() == {"space": True}
        session.notify(("sidebar", "ops", "plane.page"), {"plane_id": "space"})
        await _until(lambda: session.planes().get("space") == ["k0", "k1", "k2", "k3", "k4"])
        await _until(lambda: session.more() == {"space": False})
        # One insert of the page's new ids, after the last one held.
        assert session.writes("tree.insert")[-1] == {
            "op": "tree.insert",
            "parent": "space",
            "ids": ["k2", "k3", "k4"],
            "after": "k1",
        }
        # A removal ships one remove.
        await do(store, nuspace.cell.remove(nuspace.Cell.from_id("k1")))
        await _until(lambda: session.planes()["space"] == ["k0", "k2", "k3", "k4"])
        assert session.writes("tree.remove")[-1] == {
            "op": "tree.remove",
            "parent": "space",
            "ids": ["k1"],
        }
    finally:
        await _closed(task)


async def test_a_slot_names_the_run_it_shows(store):
    """``set_run``: the slot's node says which run's drawing to show, once an attempt began, and again per attempt.

    A run waiting for its first attempt draws nothing yet: named then, the
    browser would time its first paint from before it could start, and
    say a slow start draws nothing. A restart is a new attempt on the same
    Run: named again once it began.
    """
    await plane(store, "p1", "One", classes=["web"])
    session, task = await _tab(store)
    slot = web.Conn.connections["s1"].slots["xp1"]
    try:
        session.open_slots("p1")
        await _until(lambda: session.held("xp1").get("run") == "")
        run = await run_of(store, "p1", by="nav")
        await do(store, slot.run.set(run))
        await asyncio.sleep(0.3)
        assert session.held("xp1").get("run") == ""
        first = await began(store, run)
        await _until(lambda: session.held("xp1").get("run") == run)
        named = len(session.slot("xp1", "set_run"))
        # A restart: the same run, named again once its next attempt began.
        await do(store, nuspace.run.restart(run))
        await do(store, nuspace.run.end(run, first, EXIT_INTERRUPTED))
        await asyncio.sleep(0.3)
        assert len(session.slot("xp1", "set_run")) == named
        await began(store, run)
        await _until(lambda: len(session.slot("xp1", "set_run")) > named)
        assert session.held("xp1").get("run") == run
        # One that ends before it starts (revoked) is named, for its fallback to follow.
        revoked = await run_of(store, "p1", by="nav")
        await do(store, slot.run.set(revoked))
        await do(store, nuspace.run.stop(revoked))
        await _until(lambda: session.held("xp1").get("run") == revoked)
    finally:
        await _closed(task)
