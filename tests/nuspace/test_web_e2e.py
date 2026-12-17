"""The web layer end to end: a real kernel, nav, a tab's device feeds and nuverse's plane progs on one tab.

One space for the module, as :mod:`test_nav` holds it (the kernel up with its
carriers, the web stores beside the core ones, nav in the host, a web that
answers every tab), plus the tab's own device feeds
(:func:`~nuspace.web.device.connection.connection`) on the same fake tab.
So the tab hears both writers the browser hears: the device (the slot node,
the space store, the toaster) and the slot's run (its PlaneRef), and the
events it sends reach both.
"""

from __future__ import annotations

import asyncio
import atexit
import shutil
import tempfile
import time

import pytest
import pytest_asyncio
from _support.kernel import RAISES, Kernel, _Hold, kernel_open, prog
from _support.made import MADE, MADE_STORE
from _support.session import FakeSession, applied
from nuverse.plane import DocPlane, ListPlane
from nuverse.plane.arrangement import LayoutState

import nu
import nuspace
import nuspace.web as web
import nustd.kv
from nuspace.selector import ordered
from nuspace.shapes import ROOT, Space
from nuspace.web.device.connection import connection
from nuspace.web.device.nav import nav
from nuspace.web.device.sessions import SessionPipe
from nuspace.web.ops.info import ADDRESS_SEP
from nuspace.web.ops.space import PROGRAM
from nuspace.web.ops.specs import scan
from nuspace.web.stores import CONN_STORE, WEB_STORE
from nuspace.web.tab.selectors import selectors
from nustd.ui.core.session import Session


module_loop = pytest.mark.asyncio(loop_scope="module")

#: A deadline for waits a loaded machine stretches. Met early, it costs nothing.
SLOW = 30.0

#: A child cell: runs until stopped.
FOREVER = prog("return nu.ForeverDo(nu.Delay(0.05))")

NAME = "nuspace-web-e2e"

#: The arrangement prop a Layout paints.
ROWS = "arrangement.rows"

#: What a List ships its cells by.
LIST_OPS = {
    "arrangement.insert": "insert",
    "arrangement.remove": "remove",
    "arrangement.clear": "clear",
}

#: A plane that draws itself: its PlaneRef's first paint, then every child once.
DRAWS_ITSELF = """
import nu
from _support.once import once
from nuspace.web.refs import plane


def out():
    return plane.here().paint_protocol() >> once()
"""

#: What the browser names a cell it asks for, until the device answers with its id.
TOKEN = "t1"  # noqa: S105

_DATA = tempfile.mkdtemp(prefix="nuspace-web-e2e-")
atexit.register(shutil.rmtree, _DATA, ignore_errors=True)

SELECTORS = ordered([selectors()])


class Tab(FakeSession):
    """The shared fake tab, with the PlaneRef's frames read the way the browser joins them."""

    def ui(self, slot: str, plane: str) -> tuple[str, ...]:
        """The PlaneRef's path: under the run the slot names (``set_run``)."""
        return ("shell", "ui", slot, self.held(slot).get("run", ""), plane)

    def cells(self, slot: str, plane: str) -> list[str]:
        """A List's cells, its changes applied in order."""
        at, out = self.ui(slot, plane), []
        for f in self.frames:
            if tuple(f.ref) == at and f.op in LIST_OPS:
                out = applied(out, LIST_OPS[f.op], f.payload)
        return out

    def plane_writes(self, slot: str, plane: str) -> list[dict]:
        at = self.ui(slot, plane)
        return [f.payload for f in self.frames if f.op == "write" and tuple(f.ref) == at]

    def props(self, slot: str, plane: str) -> dict:
        """The PlaneRef's props: every write merged, by key."""
        out: dict = {}
        for w in self.plane_writes(slot, plane):
            out |= w
        return out

    def watching(self, path: tuple[str, ...], event: str) -> bool:
        return (path, event) in self._watching

    def plane_event(self, slot: str, plane: str, event: str, **fields: object) -> None:
        self.notify(self.ui(slot, plane), {"event": event, **fields})

    def created(self) -> list[dict]:
        """What creates this tab sent made, oldest first."""
        return self.writes("created", ("toast",))

    def toasts(self) -> list[dict]:
        return self.writes("show", ("toast",))


class _Book:
    """The ws server's book, for the session pipe: the tabs a test holds, by sid."""

    def __init__(self) -> None:
        self.tabs: dict[str, Tab] = {}
        self.anyone = Tab()

    def session(self, sid: str) -> Tab:
        return self.tabs.get(sid, self.anyone)


_BOOK = _Book()


@pytest_asyncio.fixture(loop_scope="module", scope="module")
async def space():
    # The web first: nav names where it answers in every run it adds.
    pipe = SessionPipe("127.0.0.1:0")
    pipe._web = _BOOK
    pipe._server = await asyncio.start_server(pipe._serve, "127.0.0.1", 0)
    at = f"127.0.0.1:{pipe._server.sockets[0].getsockname()[1]}"
    loop = asyncio.get_running_loop()
    ready, done = loop.create_future(), asyncio.Event()
    stores = nu.With(*(nustd.kv.memory_navigator(tags=(s.root,)) for s in (WEB_STORE, CONN_STORE)))
    init = nustd.kv.atomic(WEB_STORE.init()) >> nustd.kv.atomic(CONN_STORE.init())
    held = nu.let(lambda _: nu.Noop(), _=_Hold(ready, done))
    body = nu.With(MADE_STORE, stores, body=init >> nu.Race(nav(at), held))
    task = asyncio.create_task(
        nu.arun(kernel_open(body, data=_DATA, name=NAME, spares=0, selectors=SELECTORS))
    )
    waiting = asyncio.ensure_future(asyncio.shield(ready))
    finished, _ = await asyncio.wait({waiting, task}, timeout=30, return_when="FIRST_COMPLETED")
    if task in finished:
        task.result()
    k = Kernel(await waiting, done, task, _DATA, owned=True)
    yield k
    await k.close()
    await pipe.acleanup()


async def until(check, timeout: float = SLOW) -> object:
    deadline = time.monotonic() + timeout
    while True:
        got = check()
        if got:
            return got
        assert time.monotonic() < deadline, "timed out"
        await asyncio.sleep(0.02)


async def opened_tab(k: Kernel, sid: str) -> tuple[Tab, asyncio.Task]:
    """Tab ``sid``: its device feeds booted over a fake tab the session pipe also reaches."""
    tab = Tab()
    _BOOK.tabs[sid] = tab
    term = scan(["testing"]) >> connection(nu.Str(sid))
    task = asyncio.create_task(nu.arun(term, k.ctx.bind(Session, tab)))
    await until(lambda: tab.writes("tree.more"))
    return tab, task


def listed(**slots: str | tuple[str, str]) -> list[dict]:
    """``slots.open``'s list: ``slot=plane``, or ``slot=(plane, viewer)``."""
    out = []
    for s, v in slots.items():
        plane, viewer = v if isinstance(v, tuple) else (v, "")
        out.append({"slot": s, "plane": plane, "params": {}, "viewer": viewer})
    return out


def runs_of(plane: str) -> nu.Nu:
    ids = Space.run_indexes.history[plane].ids
    return nu.If(ids.exists(), nu.list(ids.keys()), nu.Literal([]))


def cell(c: str) -> dict:
    return {"kind": "cell", "cell": c}


@module_loop
async def test_a_tab_drives_doc_and_list_planes_end_to_end(space):
    k = space
    p = await k.made(nuspace.plane.add(ROOT, DocPlane.SOURCE, classes=["web"], id_into=MADE))
    c1 = await k.made(nuspace.cell.add(p, FOREVER, name="one", id_into=MADE))
    c2 = await k.made(nuspace.cell.add(p, FOREVER, name="two", id_into=MADE))
    q = await k.made(nuspace.plane.add(ROOT, ListPlane.SOURCE, classes=["web"], id_into=MADE))
    d1 = await k.made(nuspace.cell.add(q, FOREVER, name="first", id_into=MADE))
    f = await k.made(nuspace.plane.add(ROOT, RAISES, classes=["web"], id_into=MADE))
    tab, task = await opened_tab(k, "e2e")
    try:
        # The DocPlane draws itself: protocol, each category's switches, its view, the rows.
        tab.shell_event("slots.open", slots=listed(a=p))
        # The healer places each child on its own, so the rows fill in after the first paint.
        rows = [cell(c1), cell(c2)]
        props = await until(lambda: tab.props("a", p).get(ROWS) == rows and tab.props("a", p))
        assert props["protocol"] == 3
        assert props["arrangement.kind"] == "layout"
        assert props["arrangement.enabled"] is True
        assert props["membership.add.enabled"] is True
        assert props["membership.remove.enabled"] is True
        assert props["viewport.scroll.enabled"] is True
        assert props["view.width"] == "doc"
        assert tab.held("a")["plane"] == p
        assert tab.held("a")["fallback"] is None

        # A reorder request from the browser: State rewritten, painted back.
        swapped = [cell(c2), cell(c1)]
        await until(lambda: tab.watching(tab.ui("a", p), "arrangement.reorder"))
        tab.plane_event("a", p, "arrangement.reorder", rows=swapped)
        await until(lambda: tab.props("a", p)[ROWS] == swapped)
        assert await k.read(nuspace.Cell.from_id(p).state(LayoutState).layout) == swapped

        # Watched keys: the device feeds those rows, c1's exec in the slot's run among them, and no others.
        run = await until(lambda: tab.held("a").get("run"))
        key = f"{run}{ADDRESS_SEP}{c1}"
        tab.watch("runs", key)
        tab.watch("entries", f"/@{p}/@{c1}")
        await until(lambda: tab.runs().get(key, {}).get("state") == "running")
        await until(lambda: f"/@{p}/@{c1}" in tab.entries())
        assert tab.entries()[f"/@{p}/@{c1}"]["name"] == "one"
        assert set(tab.runs()) == {key}
        assert set(tab.entries()) == {f"/@{p}/@{c1}"}

        # A ListPlane in a second slot: a SpaceRef create after its last cell, made there in
        # one commit, shows in its cells.
        tab.shell_event("slots.open", slots=listed(a=p, b=q))
        await until(lambda: tab.cells("b", q) == [d1])
        assert tab.props("b", q)["arrangement.kind"] == "list"
        await until(lambda: tab.watching(("space",), "create"))
        tab.space_event("create", token=TOKEN, parent=q, kind="cell", after=d1)
        made = (await until(tab.created))[-1]
        assert made["token"] == TOKEN
        await until(lambda: tab.cells("b", q) == [d1, made["id"]])

        # A plane whose prog fails: its slot says so, with the error, never blank.
        tab.shell_event("slots.open", slots=listed(a=p, b=q, c=f))
        fallback = await until(lambda: tab.held("c")["fallback"])
        assert fallback["reason"] == "failed"
        assert "boom" in fallback["error"]

        # The explorer override: its data on the slot node, and no run started for it.
        before = await k.read(runs_of(p))
        tab.shell_event("slots.open", slots=listed(a=p, b=q, c=f, d=(p, "explorer")))
        await until(lambda: tab.held("d").get("explorer"))
        await until(lambda: tab.held("d")["cards"] == [c1, c2])
        await asyncio.sleep(1.0)
        assert await k.read(web.Conn.connections["e2e"].slots["d"].run.fallback("")) == ""
        assert await k.read(runs_of(p)) == before
        assert tab.plane_writes("d", p) == []
        assert tab.toasts() == []
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        del _BOOK.tabs["e2e"]


@module_loop
async def test_a_restarted_slot_keeps_its_run_and_its_new_attempt_redraws_under_it(space):
    k = space
    p = await k.made(nuspace.plane.add(ROOT, DRAWS_ITSELF, classes=["web"], id_into=MADE))
    c = await k.made(nuspace.cell.add(p, PROGRAM, fabrics=["ui"], classes=["web"], id_into=MADE))
    tab, task = await opened_tab(k, "rs")
    try:
        tab.shell_event("slots.open", slots=listed(a=p))
        run = await until(lambda: tab.held("a").get("run"))
        await until(lambda: tab.props("a", p).get("protocol") == 3)
        await until(lambda: any(tuple(ref[3:5]) == (run, c) for ref in drawn_now(tab)))
        first = await k.read(Space.runs[run].attempt.fallback(""))
        painted = len(protocols(tab, run, p))
        cell_frames = len([ref for ref in drawn_now(tab) if tuple(ref[3:5]) == (run, c)])
        tab.shell_event("slot.restart", slot="a")
        # A restart is a new attempt on the same Run: the slot keeps naming it.
        deadline = time.monotonic() + SLOW
        while (await k.read(Space.runs[run].attempt.fallback(""))) in ("", first):
            assert time.monotonic() < deadline, "timed out"
            await asyncio.sleep(0.05)
        # The new attempt draws itself whole again, under the same run id.
        await until(lambda: len(protocols(tab, run, p)) > painted)
        await until(
            lambda: len([r for r in drawn_now(tab) if tuple(r[3:5]) == (run, c)]) > cell_frames
        )
        assert tab.held("a")["run"] == run
        assert tab.ui("a", p) == ("shell", "ui", "a", run, p)
        # Every frame the slot drew sits under its one run id: none unrooted.
        assert all(len(ref) > 3 and ref[3] == run for ref in drawn_now(tab))
        assert tab.toasts() == []
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        del _BOOK.tabs["rs"]


def protocols(tab: Tab, run: str, plane: str) -> list[dict]:
    """The PlaneRef's protocol paints under ``run``: one per attempt that drew itself."""
    at = ("shell", "ui", "a", run, plane)
    return [
        f.payload
        for f in tab.frames
        if f.op == "write" and tuple(f.ref) == at and "protocol" in f.payload
    ]


def drawn_now(tab: Tab) -> list[tuple[str, ...]]:
    return [tuple(f.ref) for f in tab.frames if tuple(f.ref[:3]) == ("shell", "ui", "a")]
