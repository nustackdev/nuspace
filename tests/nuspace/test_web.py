"""The web device without a server or a browser.

What can be checked in process: the web selector builds a body that pickles
and roots a cell's ui under its pane, a worker unpickling it imports no web
server, web's driver compiles and validates, the feeds' reads (sidebar
branches, a pane's members, cells, statuses and infos) answer the right dicts against a store
written through ops, and one tab, live over a fake session: events run ops,
store changes ship, and a failed event toasts.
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
from nuspace.web.ops.specs import registry, scan
from nuspace.web.server.driver import ensure_favorites
from nuspace.web.shapes import Web
from nuspace.web.tab import selectors as web_selectors
from nuspace.web.tab.selectors import OnTab
from nuspace.web.ui.shell import Shell
from nuspace.web.ui.sidebar import branch, registered_entries
from nuspace.web.ui.utils import CellRoot
from nuspace.web.ui.viewer import (
    PROGRAM,
    cell_row,
    cell_status,
    loaded,
    members,
    plane_facts,
    plane_head,
    plane_info,
    slash_entries,
    status_of,
    trail,
    transfer_targets,
)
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


#: A run nav adds for pane ``x1`` of tab ``tab-7``, and its cell.
ENV = {"web": {"sid": "tab-7", "pane": "x1"}}
CHAIN = [ROOT, "p1", "c1"]
CELL = Cell.from_entry(CHAIN)


def _body():
    """A cell's program as the ``.web`` selector wraps it for a run on a tab."""
    (on_tab,) = OnTab("127.0.0.1:9")(CELL, ENV)
    return on_tab(nustd.ui.TextRef("t").set("hi"))


def test_the_web_selector_builds_a_body_that_pickles():
    body = _body()
    assert isinstance(body, nu.With)
    assert isinstance(wire.loads(wire.dumps(body)), nu.Nu)
    rewrite = CellRoot(Shell.viewer, "x1", "c1")
    assert pickle.loads(pickle.dumps(rewrite)) is not None  # noqa: S301


def test_rewrite_roots_bare_ui_under_the_cell():
    rewrite = CellRoot(Shell.viewer, "x1", "c1")
    bare = nustd.ui.TextRef("hello").set(nu.Str("hi"))
    assert rewrite(bare) is not bare
    # A store chain is not a ui chain: left alone.
    stored = Space.nodes["p1"].icon.set(nu.Str("x"))
    assert rewrite(stored) is stored


async def test_a_cells_refs_land_in_a_column_with_no_gap():
    """The cell's own node, under its pane, holds what it draws and adds no spacing of its own."""
    rooted = CellRoot(Shell.viewer, "x1", "c1")(nustd.ui.TextRef("t").set("hi"))
    session = FakeSession()
    await nu.arun(rooted, nu.Context().bind(Session, session))
    (frame,) = session.frames
    cell = next(step for step in frame.chain if step[0] == "c1")
    assert cell[1] == "Column" and cell[2] == {"gap": 0}
    assert tuple(frame.ref) == ("viewer", "cells", "x1", "c1", "t")


async def test_the_web_selector_roots_the_ui_under_the_pane_its_env_names(monkeypatch):
    """One cell run from two panes draws in each pane's own node, its old drawing erased first."""
    monkeypatch.setattr(web_selectors, "piped_session", lambda _at, _sid, body, **_: body)
    entry = OnTab("127.0.0.1:9")
    for pane in ("left", "right"):
        env = {"web": {"sid": "tab-7", "pane": pane}}
        session = FakeSession()
        (on_tab,) = entry(CELL, env)
        # Here placed as the run binds it: the selector reads the node off it, no store.
        term = nu.let(Here, on_tab(nustd.ui.TextRef("t").set("hi")), cell=CHAIN, run="", env=env)
        await nu.arun(term, nu.Context().bind(Session, session))
        assert session.erased("viewer", "cells", pane, "c1")
        drawn = [tuple(f.ref) for f in session.frames if f.op != "remove"]
        assert drawn == [("viewer", "cells", pane, "c1", "t")]


def test_worker_unpickling_imports_no_web_server(tmp_path):
    path = tmp_path / "body.pkl"
    path.write_bytes(wire.dumps((_body(), CellRoot(Shell.viewer, "x1", "c1"))))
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


def test_the_tab_side_loads_no_web_server(tmp_path):
    """The border: a carrier imports ``web.tab`` and unpickles what ``.web`` builds, and no server loads."""
    env = {"web": {"sid": "tab-7", "pane": "left"}}
    (on_tab,) = OnTab("127.0.0.1:9", "/tmp/uploads")(CELL, env)
    body = nu.let(Here, on_tab(nustd.ui.TextRef("t").set("hi")), cell=CHAIN, run="", env=env)
    path = tmp_path / "body.pkl"
    path.write_bytes(wire.dumps(body))
    code = (
        "import pickle, sys\n"
        "import nuspace.web.tab, nuspace.web.tab.selectors, nuspace.web.tab.session\n"
        "import nuspace.web.tab.here\n"
        f"pickle.loads(open({str(path)!r}, 'rb').read())\n"
        "bad = sorted(m for m in sys.modules if m.split('.')[0] in ('uvicorn', 'starlette')\n"
        "             or m == 'nuspace.web.server' or m.startswith('nuspace.web.server.'))\n"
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


# --- Sidebar rows ------------------------------------------------------------------


def _row(pid, title, parent="space", spec="", icon=DEFAULT_ICON, system=False):
    return {
        "id": pid,
        "kind": "plane",
        "title": title,
        "parent": parent,
        "spec": spec,
        "icon": icon,
        "system": system,
        "hidden": title.startswith("."),
    }


async def test_a_branch_lists_its_live_child_planes_and_never_a_cell(store):
    await plane(store, "p1", "One")
    await plane(store, "p2", "Two", parent="p1", icon="emoji:🎬")
    await plane(store, "p3", "Three", parent="p2")
    await do(store, fixed.cell("p1", "x = 1", id="c1", fabrics=[]))
    # Every plane ships, a view row or none; a dot-named one is marked hidden.
    await plane(store, "dot", ".dot")
    await plane(store, "gone", "Gone")
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("gone")))
    assert await store.read(branch(ROOT)) == [_row("p1", "One"), _row("dot", ".dot")]
    assert (await store.read(branch(ROOT)))[1]["hidden"] is True
    assert await store.read(branch("p1")) == [_row("p2", "Two", parent="p1", icon="emoji:🎬")]
    assert await store.read(branch("p3")) == []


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


# --- Viewer reads ------------------------------------------------------------------


async def test_viewer_head_and_cells(store):
    await plane(store, "p1", "Notes", icon="lucide:book", classes=["web"])
    await do(store, web.set_view("p1", width="full"))
    await do(store, fixed.cell("p1", "x = 1", id="c1", name="one", fabrics=["ui"]))
    # The browser gets the node's classes, whoever gave them.
    text = fixed.cell("p1", TEXT_SRC, spec=TEXT, id="c2", name="two", classes=["prose"], fabrics=[])
    await do(store, text)
    assert await store.read(plane_head("p1")) == {
        "absent": "",
        "title": "Notes",
        "icon": "lucide:book",
        "system": False,
        "editable": True,
        "width": "full",
        "viewer": "web",
    }
    assert await store.read(members("p1")) == [
        {"id": "c1", "name": "one"},
        {"id": "c2", "name": "two"},
    ]
    one = await store.read(cell_row("c1"))
    assert set(one) == {
        "id",
        "kind",
        "source",
        "fabrics",
        "classes",
        "system",
        "icon",
        "meta",
        "spec",
        "version",
        "created_at",
        "modified_at",
    }
    assert one["meta"] == {}
    await do(store, nuspace.cell.set_meta("c1", {"k": [1, {"a": 2}]}))
    assert (await store.read(cell_row("c1")))["meta"] == {"k": [1, {"a": 2}]}
    assert one["id"] == "c1" and one["source"] == "x = 1" and one["kind"] == "cell"
    assert one["fabrics"] == ["ui"] and one["classes"] == [] and one["version"] >= 1
    two = await store.read(cell_row("c2"))
    assert two["source"] == TEXT_SRC and two["fabrics"] == [] and two["classes"] == ["prose"]
    assert two["spec"] == TEXT and two["system"] is False
    # A child plane is no member: the pane shows cells.
    await plane(store, "kid", parent="p1")
    assert [m["id"] for m in await store.read(members("p1"))] == ["c1", "c2"]


async def test_viewer_head_absent(store):
    await plane(store, "bare")
    await plane(store, "gone")
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("gone")))
    await do(store, fixed.cell("bare", "x = 1", id="c1", fabrics=[]))
    assert (await store.read(plane_head("nope")))["absent"] == "missing"
    assert (await store.read(plane_head("gone")))["absent"] == "missing"
    assert (await store.read(plane_head("c1")))["absent"] == "missing"
    # A plane with no view row draws all the same, with the defaults.
    head = await store.read(plane_head("bare"))
    assert head["absent"] == "" and (head["editable"], head["width"]) == (True, "doc")
    # No ``web`` class: the inspector draws it, whatever its cells.
    assert head["viewer"] == "inspector"
    await store.run(ensure())
    home = await store.read(Web.roles["home"])
    assert (await store.read(plane_head(home)))["system"] is True


async def test_viewer_trail_climbs_whatever_the_sidebar_shows(store):
    await plane(store, "p1", "One", icon="lucide:book")
    await plane(store, "p2", "Two", parent="p1")
    await plane(store, "p3", "Three", parent="p2")
    # No tab, nothing expanded: the trail does not read the sidebar.
    got = await store.made(nuspace.atomic(trail("p3", into=MADE)))
    assert got == [
        {"id": "p1", "title": "One", "icon": "lucide:book"},
        {"id": "p2", "title": "Two", "icon": ""},
    ]
    assert await store.made(nuspace.atomic(trail("p1", into=MADE))) == []
    assert await store.made(nuspace.atomic(trail("nope", into=MADE))) == []


async def test_transfer_targets_are_editable_view_planes_alive_and_not_system(store):
    await plane(store, "p1", "One", icon="lucide:book")
    await plane(store, "p2", "Two")
    for p in ("p1", "p2"):
        await do(store, web.set_view(p, editable=True))
    await plane(store, "ro")
    await do(store, web.set_view("ro", editable=False))
    # No view row: not listed.
    await plane(store, "off")
    await plane(store, "gone")
    await do(store, web.set_view("gone", editable=True))
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("gone")))
    await store.run(ensure())
    assert await store.read(transfer_targets()) == [
        {"id": "p1", "title": "One", "icon": "lucide:book"},
        {"id": "p2", "title": "Two", "icon": DEFAULT_ICON},
    ]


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


async def begin(store, run, plane, cell):
    """An attempt of ``cell``'s exec in ``run`` begun, as ``cell_body`` begins one: its id."""
    chain = [ROOT, plane, cell]
    return await store.made(
        nuspace.atomic(nuspace.execs.begin(run, cell, chain, version=1, ran="", into=MADE))
    )


async def end(store, run, cell, attempt, exit, error=""):
    await do(store, nuspace.execs.end(run, cell, attempt, exit, error))


async def test_viewer_statuses(store):
    cells = ("c1", "c2", "c3", "c4", "c5")
    await plane(store, "p1")
    for c in cells:
        await do(store, fixed.cell("p1", "x = 1", id=c, fabrics=[]))

    async def states():
        return {c: await store.read(status_of(run, c)) for c in cells}

    # No run: every cell idle.
    assert {(await store.read(status_of("", c)))["state"] for c in cells} == {"idle"}
    # A run asked, not started: no exec yet reads starting.
    run = await run_of(store, "p1")
    assert {s["state"] for s in (await states()).values()} == {"starting"}
    await do(store, nuspace.run.start(run))
    made = {c: await begin(store, run, "p1", c) for c in ("c1", "c2", "c3")}
    await end(store, run, "c3", made["c3"], EXIT_FAILED, "boom")
    got = await states()
    assert got["c1"]["state"] == "running" and "started_at" not in got["c1"]
    # ``at`` is the newest stamp the read rests on: a later read never ranks below it.
    assert got["c1"]["at"] > 0 and got["c4"]["at"] == 0
    assert got["c3"]["state"] == "failed" and got["c3"]["error"] == "boom"
    assert got["c4"]["state"] == "starting"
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
        attempt = await begin(store, run, "p1", "c5")
        await end(store, run, "c5", attempt, exit)
        assert (await states())["c5"]["state"] == state, exit
    # The run over: a cell with no exec in it reads idle.
    await do(store, nuspace.run.end(run, EXIT_OK))
    assert (await states())["c4"]["state"] == "idle"


async def test_viewer_plane_info_reads_the_row_and_the_panes_run(store):
    await plane(store, "p1", spec="testing.plain", classes=["board"])
    await plane(store, "p2", parent="p1")
    for c in ("c1", "c2"):
        await do(store, fixed.cell("p1", "x = 1", id=c, fabrics=[]))
    pane = web.Conn.connections["s1"].panes["x1"]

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
    await do(store, pane.run.set(run))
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
    # Another pane on the same plane follows its own run: none here.
    assert (await store.read(plane_info("s1", "x2", "p1")))["run"]["id"] == ""

    # A listing scanned again without the spec: no label.
    await store.run(scan([]))
    assert (await store.read(plane_info("s1", "x1", "p1")))["label"] == ""


async def test_plane_facts_are_plane_info_with_no_pane_and_no_run(store):
    await plane(store, "p1", spec="testing.plain", classes=["board"])
    await plane(store, "p2", parent="p1")
    await do(store, fixed.cell("p1", "x = 1", id="c1", fabrics=[]))
    await store.run(scan(["testing"]))
    run = await run_of(store, "p1", by="nav")
    await do(store, web.Conn.connections["s1"].panes["x1"].run.set(run))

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


async def test_a_pane_loads_the_cells_its_runs_prog_drives(store):
    await plane(store, "p1")
    cells = ("c1", "c2", "c3", "c4", "c5", "c6")
    for c in cells:
        await do(store, fixed.cell("p1", "x = 1", id=c, fabrics=[]))
    await plane(store, "kid", parent="p1")
    await do(store, fixed.cell("kid", "x = 1", id="k1", fabrics=[]))

    async def held(run):
        return set(await store.read(loaded(run, "p1")))

    # No run, or one not started: nothing loads.
    assert await held("") == set()
    run = await run_of(store, "p1", by="nav")
    assert await held(run) == set()
    await do(store, nuspace.run.start(run))
    made = {c: await begin(store, run, "p1", c) for c in cells}
    # A grandchild's exec (under a child plane) is no cell of this pane.
    kid = await store.made(
        nuspace.atomic(
            nuspace.execs.begin(
                run, "kid/k1", [ROOT, "p1", "kid", "k1"], version=1, ran="", into=MADE
            )
        )
    )
    assert kid and await held(run) == set(cells)
    # Ended on its own (ok, failed): still driven.
    await end(store, run, "c1", made["c1"], EXIT_OK)
    await end(store, run, "c2", made["c2"], EXIT_FAILED, "boom")
    # Asked to end, nothing on its way: let go.
    await end(store, run, "c3", made["c3"], EXIT_INTERRUPTED)
    # Asked to end for an edit or a restart: driven until its next attempt begins.
    await do(store, nuspace.cell.set_prog("c4", "x = 2"))
    await end(store, run, "c4", made["c4"], EXIT_INTERRUPTED)
    await do(store, nuspace.execs.restart(run, "c5"))
    await end(store, run, "c5", made["c5"], EXIT_INTERRUPTED)
    # Stopped: let go, whatever it ended by.
    await do(store, nuspace.execs.stop(run, "c6"))
    await end(store, run, "c6", made["c6"], EXIT_INTERRUPTED)
    assert await held(run) == {"c1", "c2", "c4", "c5"}
    # Removed from the plane: not loaded, however its exec ended.
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("c1")))
    assert await held(run) == {"c2", "c4", "c5"}
    # The run over: nothing loads.
    await do(store, nuspace.run.end(run, EXIT_OK))
    assert await held(run) == set()


async def test_a_loaded_cells_status_carries_its_exec_in_the_pane(store):
    await plane(store, "p1")
    await do(store, fixed.cell("p1", TEXT_SRC, spec=TEXT, id="c1", fabrics=["ui"]))
    assert (await store.read(cell_status("", "c1")))["run"]["id"] == ""
    run = await run_of(store, "p1", by="nav")
    await do(store, nuspace.run.start(run))
    attempt = await begin(store, run, "p1", "c1")
    await end(store, run, "c1", attempt, EXIT_FAILED, "boom")
    got = await store.read(cell_status(run, "c1"))
    assert set(got) == {"cell_id", "state", "error", "run"}
    assert got["cell_id"] == "c1" and got["state"] == "failed" and got["error"] == "boom"
    last = got["run"]
    assert last["id"] == attempt and last["by"] == "nav" and last["version"] == 1
    assert last["exit"] == EXIT_FAILED and last["error"] == "boom"
    assert last["started_at"] > 0 and last["ended_at"] >= last["started_at"]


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


#: Where the pane on p1 hears its events: pane ``xp1``.
PANE = ("viewer", "panes", "xp1", "ops")


def opened(*planes: str, params: dict | None = None, **panes: str) -> dict:
    """A ``planes.open``: pane ``x<plane>`` per plane given, then any ``pane=plane`` pairs, left to right."""
    shown = {f"x{p}": p for p in planes} | panes
    return {"pane_ids": list(shown), "planes": shown, "params": params or {}}


#: Where the browser sends ``planes.open``.
OPEN = ("viewer", "ops", "planes.open")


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


def _sidebar_info(session):
    """The sidebar's answers to ``plane.info``, in order."""
    return [
        f.payload["info"]
        for f in session.frames
        if tuple(f.ref) == ("sidebar",)
        and isinstance(f.payload, dict)
        and f.payload.get("op") == "set_plane_info"
    ]


async def _tab(store, sid="s1"):
    """Tab ``sid`` booted over a fake session: the session and its task."""
    from nuspace.web.server.device import connection

    session = FakeSession()
    ctx = store.ctx.bind(Session, session)
    task = asyncio.create_task(nu.arun(scan(["testing"]) >> connection(nu.Str(sid)), ctx))
    await _until(lambda: session.writes("set_branch"), BOOT_TIMEOUT)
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
        assert next(f.ref for f in session.frames if f.payload is menu) == ("viewer",)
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


async def _until_read(store, term, value, timeout: float = 5.0) -> None:
    """Wait until ``term`` reads ``value``."""
    deadline = asyncio.get_running_loop().time() + timeout
    while await store.read(term) != value:
        assert asyncio.get_running_loop().time() < deadline, "timed out"
        await asyncio.sleep(0.01)


async def test_tab_live(store):
    from nuspace.web.server.device import connection

    await plane(store, "p1", "Notes")
    await do(store, fixed.cell("p1", "x = 1", id="c1", name="one", fabrics=[]))
    session = FakeSession()
    ctx = store.ctx.bind(Session, session)
    task = asyncio.create_task(nu.arun(scan(["testing"]) >> connection(nu.Str("s1")), ctx))
    tabs = web.Conn.connections

    def on(op):
        return (*PANE, op)

    def cells():
        return session.cells("xp1")

    def head():
        return session.pane("xp1", "set_head")[-1]

    try:
        # Boot: the tab's row, the shell seeded, the sidebar shipped.
        await _until(lambda: session.writes("set_branch"), BOOT_TIMEOUT)
        assert session.frames[0].op == "remove"
        assert {f.ref for f in session.frames if f.op == "init"} >= {
            ("sidebar",),
            ("viewer",),
            ("toast",),
            ("desks",),
        }
        assert list(session.tree()) == ["space", "p1"]
        assert await store.read(nu.list(tabs["s1"].order)) == []

        # planes.open: the panes written, the pane's head, order and loaded set shipped, a visit.
        session.notify(OPEN, opened("p1", params={"xp1": {"q": "x"}}))
        await _until(lambda: session.loaded("xp1") is not None and session.cells("xp1"))
        await _until(lambda: session.pane("xp1", "set_head"))
        assert await store.read(nu.list(tabs["s1"].order)) == ["xp1"]
        assert await store.read(tabs["s1"].panes["xp1"].plane) == "p1"
        assert await store.read(tabs["s1"].panes["xp1"].params) == {"q": "x"}
        assert await store.read(nu.list(web.Web.recents)) == [[ROOT, "p1"]]
        # Its one cell does not draw: the inspector draws the plane.
        assert head() == {
            "op": "set_head",
            "title": "Notes",
            "icon": DEFAULT_ICON,
            "system": False,
            "editable": True,
            "width": "doc",
            "viewer": "inspector",
        }
        # An inspector pane runs nothing, so it loads nothing: bare rows by name.
        assert cells() == [{"id": "c1", "loaded": False, "name": "one"}]
        assert session.loaded("xp1") == [] and session.statuses("xp1") == {}

        # Pane events run ops on the pane's own path: a cell from a spec, a
        # starter cell, a move, web flags.
        # A create carries the layout with the new cell in place.
        # It holds the browser's token where the cell goes; the server swaps in the id.
        top = {"body": [{"kind": "cell", "cell": "t1"}, {"kind": "cell", "cell": "c1"}]}
        session.notify(on("cell.create"), {"token": "t1", "name": TEXT, "layout": top})
        await _until(lambda: len(session.created()) == 1)
        c2 = session.created()[-1]["id"]
        assert session.created()[-1] == {"op": "created", "token": "t1", "id": c2, "name": "text"}
        laid = [{"kind": "cell", "cell": c2}, {"kind": "cell", "cell": "c1"}]
        await _until(lambda: (session.layout("xp1") or {}).get("body") == laid)
        await _until(lambda: any(c["id"] == c2 for c in cells()))
        assert await store.read(nu.str(Space.nodes[c2].prog)) == TEXT_SRC
        # Its classes are its install's: the starter alone gets ``web`` here.
        assert await store.read(Space.nodes[c2].classes) == ["prose"]
        assert await store.read(Space.nodes[c2].spec) == TEXT
        # The starter program draws; the plane's viewer is its own class's, not its cells'.
        session.notify(on("cell.create"), {"token": "t2", "name": "", "layout": {}})
        await _until(lambda: len(session.created()) == 2)
        c3 = session.created()[-1]["id"]
        await _until(lambda: cells()[-1]["id"] == c3)
        assert await store.read(nu.str(Space.nodes[c3].prog)) == PROGRAM
        assert await store.read(Space.nodes[c3].fabrics) == ["ui"]
        assert await store.read(Space.nodes[c3].classes) == ["web"]
        assert head()["viewer"] == "inspector"
        session.notify(on("cell.move"), {"cell_id": c3, "before": "c1"})
        await _until(lambda: cells()[0]["id"] == c3)
        session.notify(on("cell.update"), {"cell_id": "c1", "source": "y = 2"})
        await _until_read(store, nu.str(Space.nodes["c1"].prog), "y = 2")
        session.notify(on("plane.web"), {"flags": {"width": "board"}})
        await _until(lambda: head()["width"] == "board")

        # A rename and an icon reship the head and the trail's readers, never the cells.
        shipped = len(session.pane("xp1", "set_order")) + len(session.pane("xp1", "set_cell"))
        session.notify(on("plane.rename"), {"title": "Notes-2"})
        await _until(lambda: head()["title"] == "Notes-2")
        session.notify(on("plane.icon"), {"icon": "emoji:📓"})
        await _until(lambda: head()["icon"] == "emoji:📓")
        await asyncio.sleep(0.2)
        assert (
            len(session.pane("xp1", "set_order")) + len(session.pane("xp1", "set_cell")) == shipped
        )
        # A cell edit in a pane that has not loaded it ships nothing, never the head.
        session.notify(on("cell.update"), {"cell_id": "c1", "source": "y = 3"})
        await _until_read(store, nu.str(Space.nodes["c1"].prog), "y = 3")
        assert session.pane("xp1", "set_cell") == []
        assert head()["title"] == "Notes-2"
        assert await store.read(entry(ROOT, "p1").name) == "Notes-2"

        # Sidebar events: a plane made from a spec under p1, an expand loads it.
        session.notify(
            ("sidebar", "ops", "plane.create"),
            {"token": "t3", "parent_id": "p1", "spec": "testing.jobs", "title": "Two"},
        )
        await _until(lambda: len(session.created()) == 3)
        p2 = session.created()[-1]["id"]
        assert session.created()[-1]["name"] == "Two"
        # It hangs under a closed branch: not shipped until p1 opens.
        assert p2 not in session.tree()
        session.notify(("sidebar", "ops", "plane.expand"), {"plane_id": "p1"})
        await _until(lambda: p2 in session.tree())
        assert session.tree()["p1"]["children"] == [p2]
        assert session.tree()[p2]["spec"] == "testing.jobs"
        # A row's menu asks for its plane's facts: no pane, no run.
        session.notify(("sidebar", "ops", "plane.info"), {"plane_id": "p1"})
        await _until(lambda: _sidebar_info(session))
        info = _sidebar_info(session)[-1]
        assert info["plane_id"] == "p1" and info["children"] == 1
        assert "run" not in info and "prog" not in info
        session.notify(("sidebar", "ops", "plane.rename"), {"plane_id": p2, "title": "Deux"})
        await _until(lambda: session.tree()[p2]["title"] == "Deux")
        session.notify(
            ("sidebar", "ops", "plane.move"),
            {"plane_id": p2, "parent_id": "space", "before": "p1"},
        )
        await _until(lambda: session.tree()["space"]["children"] == [p2, "p1"])
        assert await store.read(parent_of(p2)) == ROOT
        # The same parent again: a reorder among siblings, not a transfer.
        session.notify(
            ("sidebar", "ops", "plane.move"),
            {"plane_id": p2, "parent_id": "space", "after": "p1"},
        )
        await _until(lambda: session.tree()["space"]["children"] == ["p1", p2])
        session.notify(("sidebar", "ops", "plane.delete"), {"plane_id": p2})
        await _until(lambda: p2 not in session.tree())
        # A branch ships its parent, its ids and the rows that changed, nothing else.
        assert set(session.writes("set_branch")[-1]) == {"op", "parent", "ids", "rows"}
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    # Every way out drops the tab.
    assert await store.read(tabs.contains("s1")) is False


async def test_a_pane_is_its_own_node(store):
    """Each pane hears its own events, a delete turns it absent, a close erases its node."""
    await plane(store, "p1", "One")
    await plane(store, "p2", "Two")
    session, task = await _tab(store)

    def on(pane, op):
        return ("viewer", "panes", pane, "ops", op)

    try:
        session.notify(OPEN, opened("p1", "p2"))
        await _until(lambda: session.pane("xp1", "set_head") and session.pane("xp2", "set_head"))
        assert session.pane("xp2", "set_trail")[-1] == {"op": "set_trail", "trail": []}

        # p2's rename on p2's pane renames p2 alone, and only p2's head reships.
        p1_heads = len(session.pane("xp1", "set_head"))
        session.notify(on("xp2", "plane.rename"), {"title": "Deux"})
        await _until(lambda: session.pane("xp2", "set_head")[-1]["title"] == "Deux")
        assert await store.read(entry(ROOT, "p1").name) == "One"
        await asyncio.sleep(0.2)
        assert len(session.pane("xp1", "set_head")) == p1_heads

        # A delete from the pane: the plane goes, the pane is told it is missing.
        session.notify(on("xp2", "plane.delete"), {})
        await _until(lambda: session.pane("xp2", "set_absent"))
        assert session.pane("xp2", "set_absent")[-1] == {"op": "set_absent", "reason": "missing"}
        assert await store.read(entry(ROOT, "p2").removed_at.exists()) is True

        # Closed: its node erased, the other pane's kept.
        session.notify(OPEN, opened("p1"))
        await _until(lambda: session.erased("viewer", "panes", "xp2"))
        assert not session.erased("viewer", "panes", "xp1")

        # A late event for the closed pane has nobody listening: nothing runs, nothing toasts.
        session.notify(on("xp2", "plane.rename"), {"title": "Late"})
        await asyncio.sleep(0.2)
        assert await store.read(entry(ROOT, "p2").name) == "Deux"
        assert session.toasts() == []
    finally:
        await _closed(task)


async def test_one_plane_in_two_panes_of_one_tab(store):
    """Two panes on one plane: each its own node, params, events and close; a plane write reaches both."""
    await plane(store, "p1", "One", classes=["web"])
    await do(store, fixed.cell("p1", PROGRAM, id="c1", fabrics=["ui"]))
    session, task = await _tab(store)
    pane = web.Conn.connections["s1"].panes
    try:
        session.notify(
            OPEN, opened(left="p1", right="p1", params={"left": {"id": "1"}, "right": {"id": "2"}})
        )
        await _until(lambda: session.cells("left") and session.cells("right"))
        await _until(lambda: session.pane("left", "set_head") and session.pane("right", "set_head"))
        assert session.pane("left", "set_head")[-1]["viewer"] == "web"
        assert await store.read(pane["left"].params) == {"id": "1"}
        assert await store.read(pane["right"].params) == {"id": "2"}
        assert await store.read(pane["left"].plane) == await store.read(pane["right"].plane)
        # One visit for the plane.
        assert await store.read(nu.list(web.Web.recents)) == [[ROOT, "p1"]]

        # A restart asked on one pane is that pane's.
        session.notify(("viewer", "panes", "left", "ops", "plane.restart"), {})
        await _until_store(store, pane["left"].restart != "")
        assert await store.read(pane["right"].restart) == ""
        # A rename from one pane reaches both heads.
        session.notify(("viewer", "panes", "right", "ops", "plane.rename"), {"title": "Uno"})
        await _until(lambda: session.pane("left", "set_head")[-1]["title"] == "Uno")
        await _until(lambda: session.pane("right", "set_head")[-1]["title"] == "Uno")

        # Closing one erases its node and its cells only.
        session.notify(OPEN, opened(right="p1", params={"right": {"id": "2"}}))
        await _until(lambda: session.erased("viewer", "panes", "left"))
        assert session.erased("viewer", "cells", "left")
        assert not session.erased("viewer", "panes", "right")
        assert not session.erased("viewer", "cells", "right")
        assert await store.read(nu.list(web.Conn.connections["s1"].order)) == ["right"]
        assert session.toasts() == []
    finally:
        await _closed(task)


async def test_an_inspector_pane_gets_its_head_and_plane_info_and_no_run(store):
    """A plane without the ``web`` class: the inspector draws it, pushed its info, and it runs nothing."""
    await plane(store, "off", "Off", spec="testing.plain")
    await do(store, fixed.cell("off", "x = 1", id="c1", fabrics=[]))
    session, task = await _tab(store)
    try:
        session.notify(OPEN, opened("off"))
        await _until(lambda: session.pane("xoff", "set_head"))
        assert session.pane("xoff", "set_head")[-1]["viewer"] == "inspector"
        # Pushed on open, unasked, its counts among it.
        await _until(lambda: session.pane("xoff", "set_plane_info"))
        info = session.pane("xoff", "set_plane_info")[-1]["info"]
        assert info["plane_id"] == "off" and info["label"] == "Plain"
        assert info["cells"] == 1 and info["children"] == 0
        assert info["run"]["id"] == ""
        # And again on a change to its entries: a cell added, a plane inside it.
        pushed = len(session.pane("xoff", "set_plane_info"))
        await do(store, fixed.cell("off", "y = 1", id="c2", fabrics=[]))
        await _until(lambda: len(session.pane("xoff", "set_plane_info")) > pushed)
        await _until(lambda: len(session.cells("xoff")) == 2)
        await plane(store, "kid", parent="off")
        await _until(lambda: session.pane("xoff", "set_plane_info")[-1]["info"]["children"] == 1)
        assert session.pane("xoff", "set_plane_info")[-1]["info"]["cells"] == 2
        # A rename is the head's: the info does not ship again.
        pushed = len(session.pane("xoff", "set_plane_info"))
        session.notify(("viewer", "panes", "xoff", "ops", "plane.rename"), {"title": "Off-2"})
        await _until(lambda: session.pane("xoff", "set_head")[-1]["title"] == "Off-2")
        await asyncio.sleep(0.2)
        assert len(session.pane("xoff", "set_plane_info")) == pushed
        # The inspector runs nothing: every cell a bare row.
        assert session.loaded("xoff") == []
        assert session.writes("set_absent") == []
        assert await store.read(web.Conn.connections["s1"].panes["xoff"].run) == ""
        assert session.toasts() == []
    finally:
        await _closed(task)


async def test_a_pane_listed_with_no_row_draws_nothing_and_says_nothing(store, capsys):
    """A pane closed as its arm starts (the tab went) has no row to read a plane from: no node, no report."""
    session, task = await _tab(store)
    try:
        capsys.readouterr()
        # The arm's key without its row, as the arm of a pane just closed finds it.
        await do(store, web.Conn.connections["s1"].order.set(["ghost"]))
        await asyncio.sleep(0.5)
        assert "nuspace web pane" not in capsys.readouterr().out
        assert not [f for f in session.frames if f.ref[:3] == ("viewer", "panes", "ghost")]
    finally:
        await _closed(task)


async def test_a_url_asked_is_resolved_on_the_viewer(store):
    """``url.resolve``: a path URL, a permalink with a path, and a URL naming nothing, each answered once."""
    await plane(store, "a", "A")
    await plane(store, "b", "B", parent="a")
    session, task = await _tab(store)
    ask = ("viewer", "ops", "url.resolve")

    def answers():
        return {w["url"]: w["id"] for w in session.writes("set_resolved")}

    try:
        for url in ("/c/A/B", "/c/@a/B", "/c/A/Nope"):
            session.notify(ask, {"url": url})
        await _until(lambda: len(answers()) == 3)
        assert answers() == {"/c/A/B": "b", "/c/@a/B": "b", "/c/A/Nope": ""}
        assert len(session.writes("set_resolved")) == 3
        assert len(session.writes("set_resolved", ("viewer",))) == len(
            session.writes("set_resolved")
        )
        assert session.toasts() == []
    finally:
        await _closed(task)


async def test_a_cell_transferred_from_a_pane_leaves_it(store):
    """``cell.targets`` is answered once on the pane; ``cell.transfer`` moves the cell, a refusal toasts."""
    await plane(store, "p1", "One")
    await plane(store, "p2", "Two")
    # Transfer targets are the planes with a view row.
    for p in ("p1", "p2"):
        await do(store, web.set_view(p, editable=True))
    await do(store, fixed.cell("p1", "x = 1", id="c1", fabrics=[]))
    await do(store, fixed.cell("p1", "x = 2", id="c2", fabrics=[]))
    await do(store, fixed.cell("p2", "y = 1", id="d1", fabrics=[]))
    session, task = await _tab(store)

    def ids(pane):
        return [c["id"] for c in session.cells(pane)]

    try:
        session.notify(OPEN, opened("p1", "p2"))
        await _until(lambda: session.cells("xp1") and session.cells("xp2"))
        assert ids("xp1") == ["c1", "c2"]
        # Nothing ships the targets until a pane asks: then once, on that pane.
        assert session.writes("set_targets") == []
        session.notify((*PANE, "cell.targets"), {})
        await _until(lambda: session.pane("xp1", "set_targets"))
        assert [t["id"] for t in session.pane("xp1", "set_targets")[-1]["planes"]] == ["p1", "p2"]
        # The pane's own plane: pushed, its cells counted.
        await _until(
            lambda: any(w["info"].get("cells") == 2 for w in session.pane("xp1", "set_plane_info"))
        )

        # No anchor: the end of the target. An anchor there: before it.
        session.notify((*PANE, "cell.transfer"), {"cell_id": "c1", "plane_id": "p2"})
        await _until(lambda: ids("xp1") == ["c2"] and ids("xp2") == ["d1", "c1"])
        session.notify(
            (*PANE, "cell.transfer"), {"cell_id": "c2", "plane_id": "p2", "before": "d1"}
        )
        await _until(lambda: ids("xp1") == [] and ids("xp2") == ["c2", "d1", "c1"])
        assert await store.read(parent_of("c2")) == "p2"

        # Its own plane is refused, and toasts.
        p2 = ("viewer", "panes", "xp2", "ops")
        session.notify((*p2, "cell.transfer"), {"cell_id": "d1", "plane_id": "p2"})
        await _until(lambda: session.toasts())
        assert session.toasts()[-1]["type"] == "Refused"
        # A rename ships no targets: they are asked for again, fresh.
        session.notify((*PANE, "plane.rename"), {"title": "Uno"})
        await _until(lambda: session.pane("xp1", "set_head")[-1]["title"] == "Uno")
        await asyncio.sleep(0.2)
        assert len(session.writes("set_targets")) == 1
        session.notify((*PANE, "cell.targets"), {})
        await _until(lambda: len(session.pane("xp1", "set_targets")) == 2)
        assert session.pane("xp1", "set_targets")[-1]["planes"][0]["title"] == "Uno"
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
        session.notify(OPEN, opened("d"))
        await _until(lambda: "d" in session.tree())
        tree = session.tree()
        assert [tree[p]["parent"] for p in ("b", "c", "d")] == ["a", "b", "c"]
        # The plane's own branch stays closed: its child ships no row.
        assert "e" not in tree
        assert tree["d"]["children"] == []
        assert await store.read(tabs["s1"].expanded.extract()) == {
            "a": True,
            "b": True,
            "c": True,
        }
        # Another tab's folds are its own.
        assert await store.read(tabs["s2"].expanded.extract()) == {}
    finally:
        await _closed(task)


async def test_a_pane_closed_and_reopened_at_once_is_shipped_again(store):
    """The browser drops a closed pane's node at once: a reopen gets its head and cells again.

    The close and the reopen go back to back, before the server settles, so
    the tab's pane order may read the same before and after.
    """
    await plane(store, "p1", "One")
    await plane(store, "p2", "Two")
    session, task = await _tab(store)
    try:
        session.notify(OPEN, opened("p1", "p2"))
        await _until(lambda: session.pane("xp1", "set_head") and session.pane("xp1", "set_order"))
        await asyncio.sleep(0.3)
        heads, cells = len(session.pane("xp1", "set_head")), len(session.pane("xp1", "set_order"))
        session.notify(OPEN, opened("p2"))
        session.notify(OPEN, opened("p1", "p2"))
        await _until(lambda: len(session.pane("xp1", "set_head")) > heads)
        await _until(lambda: len(session.pane("xp1", "set_order")) > cells)
        # Whatever erase went out for p1's pane went before its new head.
        last_erase = max(
            (
                i
                for i, f in enumerate(session.frames)
                if f.op == "remove" and tuple(f.ref) == ("viewer", "panes", "xp1")
            ),
            default=-1,
        )
        last_head = max(
            i
            for i, f in enumerate(session.frames)
            if isinstance(f.payload, dict)
            and f.payload.get("op") == "set_head"
            and tuple(f.ref) == ("viewer", "panes", "xp1")
        )
        assert last_erase < last_head
    finally:
        await _closed(task)


async def test_undo_on_the_toaster_restores_a_plane_and_cells(store):
    """The Undo of a delete toast rides the toaster: plane or cells back, a refusal toasts."""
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
    undo = ("toast", "ops")
    try:
        session.notify(("sidebar", "ops", "plane.delete"), {"plane_id": "p2"})
        await _until(lambda: "p2" not in session.tree())
        session.notify((*undo, "plane.restore"), {"plane_id": "p2"})
        await _until(lambda: "p2" in session.tree())
        assert await store.read(nuspace.cell.exists(nuspace.Cell.from_id("p2"))) is True

        await store.run(
            nuspace.atomic(
                nuspace.cell.remove(nuspace.Cell.from_id("a"))
                >> nuspace.cell.remove(nuspace.Cell.from_id("b"))
            )
        )
        session.notify((*undo, "cell.restore"), {"cell_ids": ["b", "a"]})
        cells = nu.list(nuspace.plane.children("p1"))
        # A removal only stamps the entry: a restored cell is back where it was.
        await _until_store(store, cells == nu.Literal(["a", "b", "c"]))
        assert session.toasts() == []

        # Not removed: refused, and told.
        session.notify((*undo, "cell.restore"), {"cell_ids": ["c"]})
        await _until(lambda: session.toasts())
        assert session.toasts()[-1]["type"] == "Refused"
    finally:
        await _closed(task)


async def test_a_failed_event_toasts_its_type_and_message(store):
    await plane(store, "p1", "One")
    await store.run(ensure())
    session, task = await _tab(store)
    try:
        # A refused op: home is a system plane.
        home = await store.read(Web.roles["home"])
        session.notify(("sidebar", "ops", "plane.delete"), {"plane_id": home})
        await _until(lambda: session.toasts())
        (shown,) = session.toasts()
        assert shown["op"] == "show" and shown["type"] == "Refused"
        assert "system plane" in shown["message"]
        # A plane made under a name taken: Exists. The arm kept listening.
        session.notify(
            ("sidebar", "ops", "plane.create"),
            {"token": "t1", "parent_id": "space", "spec": "testing.jobs", "title": "One"},
        )
        await _until(lambda: len(session.toasts()) == 2)
        assert session.toasts()[-1]["type"] == "Exists"
        # Every plane is made from a spec: none named is Missing.
        session.notify(
            ("sidebar", "ops", "plane.create"),
            {"token": "t2", "parent_id": "space", "spec": "", "title": ""},
        )
        await _until(lambda: len(session.toasts()) == 3)
        assert session.toasts()[-1]["type"] == "Missing"
        # A malformed event raises and toasts like any other failure.
        session.notify(("sidebar", "ops", "plane.rename"), {"plane_id": "p1"})
        await _until(lambda: len(session.toasts()) == 4)
        assert session.toasts()[-1]["type"] == "ValueError"
        assert "'title'" in session.toasts()[-1]["message"]
        # Pane events need the pane open: they ride its own path.
        session.notify(OPEN, opened("p1"))
        await _until(lambda: session.pane("xp1", "set_head"))
        session.notify((*PANE, "plane.web"), {"flags": {"wide": True}})
        await _until(lambda: len(session.toasts()) == 5)
        assert session.toasts()[-1]["type"] == "ValueError"
        # A cell restart for a cell on no plane of this pane.
        await plane(store, "p2", "Two")
        await do(store, fixed.cell("p2", "x = 1", id="other", fabrics=[]))
        session.notify((*PANE, "cell.restart"), {"cell_id": "other"})
        await _until(lambda: len(session.toasts()) == 6)
        assert session.toasts()[-1]["type"] == "Missing"
        # Opening a plane that never lands: told it is missing after the wait, no toast.
        session.notify(OPEN, opened("ghost"))
        await _until(lambda: session.writes("set_absent"), timeout=6.0)
        assert session.pane("xghost", "set_absent")[-1] == {"op": "set_absent", "reason": "missing"}
        # The tab still works.
        heads = len(session.pane("xp1", "set_head"))
        session.notify(OPEN, opened("p1"))
        await _until(lambda: len(session.pane("xp1", "set_head")) > heads)
        assert len(session.toasts()) == 6
    finally:
        await _closed(task)


async def test_a_plane_opened_before_it_lands_is_waited_for(store, monkeypatch):
    """The browser opens a plane while its create is in flight: the pane is waited for, then shipped."""
    from nuspace.web.server import device

    # Room for the commit to land well past the wait's early looks.
    monkeypatch.setattr(device, "OPEN_WAIT", 8.0)
    session, task = await _tab(store)
    try:
        session.notify(OPEN, opened("late"))
        # Past the wait's early looks: what lands from here on is heard.
        await asyncio.sleep(1.5)
        await do(store, fixed.plane(ROOT, PROG, id="late", name="Late"))
        order = web.Conn.connections["s1"].order
        await _until_store(store, nu.list(order) == nu.Literal(["xlate"]))
        await _until(lambda: session.pane("xlate", "set_head"))
        assert session.pane("xlate", "set_head")[-1]["title"] == "Late"
        assert session.toasts() == []
    finally:
        await _closed(task)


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
    from nuspace.web.server.device import tab_arm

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
