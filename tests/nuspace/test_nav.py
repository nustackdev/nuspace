"""nav with the real kernel: a run per open plane viewer slot, added on open, restarted in place, stopped on close.

One space for the module: the kernel up with its carriers, the web
device's stores beside the core ones, nav running in the host as the web
device runs it, and a web that answers every tab (a session pipe over tabs
with no socket), since a plane on a tab draws on it and fails with no web.
nav names the pipe's address in every run it adds, as web names its own.
Cells run headless (no ``web`` class: the ``*`` entry hides the plane's
session from them), except where a test runs one on a tab whose env names
an address nobody answers, and a cell added from a tab, which gets ``web``
and draws on that tab.
Every test opens its own tab and planes and polls the store until nav and
the kernel have acted.
"""

from __future__ import annotations

import asyncio
import atexit
import shutil
import socket
import tempfile
import time
from typing import TYPE_CHECKING

import pytest
import pytest_asyncio
from _support.kernel import (
    ASYNC,
    RAISES,
    SET_42,
    Kernel,
    _Hold,
    init_stores,
    kernel_open,
    navigators,
    prog,
    texts,
    workers_named,
)
from _support.made import MADE, MADE_STORE
from nuverse.progs.parallel import serve

import nu
import nuspace
import nuspace.web as web
import nustd.fs
import nustd.kv
from nuspace import kernel
from nuspace.kernel import CLOSED, LEFT_OVER
from nuspace.kernel.dispatch import loop
from nuspace.selector import ordered
from nuspace.shapes import EXIT_FAILED, EXIT_LOST, ROOT, Space
from nuspace.space.blocks.workers import worker_pool
from nuspace.space.local import binding
from nuspace.space.local.layout import DATA
from nuspace.web.device.nav import BY, _turn, nav
from nuspace.web.device.nav import slot as slot_arm
from nuspace.web.device.sessions import SessionPipe
from nuspace.web.ops.space import PROGRAM
from nuspace.web.ops.specs import scan
from nuspace.web.stores import CONN_STORE, WEB_STORE
from nuspace.web.tab.selectors import selectors
from nustd.ui.core import OP_NOTIFY, Frame, WsSession
from nustd.ui.core.session import Session


if TYPE_CHECKING:
    from collections.abc import Callable


module_loop = pytest.mark.asyncio(loop_scope="module")

#: A deadline for waits a loaded machine stretches. Met early, it costs nothing.
SLOW = 20.0

#: Runs until stopped.
FOREVER = prog("return nu.ForeverDo(nu.Delay(0.05))")

#: Prints the slot its run draws in, then runs until stopped.
PANE_OF = prog(
    "import nuspace.web as web",
    "return nu.print(web.slot_id()) >> nu.ForeverDo(nu.Delay(0.05))",
)

#: A plane that draws itself: its PlaneRef's first paint, then every child once, here.
DRAWS_ITSELF = """
import nu
from _support.once import once
from nuspace.web.refs import plane


def out():
    return plane.here().paint_protocol() >> once()
"""

#: A cell that draws a bare ui ref, with no ``web`` class to root it on a tab.
DRAWS_BARE = prog(
    "import nustd.ui",
    'return nustd.ui.TextRef("leak").set("hi")',
)

#: What the module's kernel calls its carriers.
NAME = "nuspace-nav"


def _dead_address() -> str:
    """``host:port`` nobody listens on."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return f"127.0.0.1:{s.getsockname()[1]}"


_DEAD = _dead_address()

#: The module space's data dir.
_DATA = tempfile.mkdtemp(prefix="nuspace-nav-")
# Every xdist worker imports this module; only the one whose ``space`` fixture runs removes it.
atexit.register(shutil.rmtree, _DATA, ignore_errors=True)

#: Web's own entries, as local hands them to the kernel.
SELECTORS = ordered([selectors()])


class _Tab(WsSession):
    """A browser tab with no socket: frames sent are kept, notifies are fired by hand."""

    def __init__(self) -> None:
        super().__init__(ws=None)
        self.frames: list[Frame] = []

    async def send(self, frame: Frame) -> None:
        self.frames.append(frame)

    def notify(self, path: tuple[str, ...], payload: dict) -> None:
        self._dispatch(Frame(OP_NOTIFY, ref=path, payload=payload))

    def shipped(self, slot: str, op: str) -> bool:
        """Whether ``op`` went out on the slot's own node: its feed is up."""
        at = ("shell", "slots", slot)
        return any(
            tuple(f.ref) == at and isinstance(f.payload, dict) and f.payload.get("op") == op
            for f in self.frames
        )

    def drawn(self, *under: str) -> list[Frame]:
        """The writes on a path under ``under``."""
        return [f for f in self.frames if tuple(f.ref[: len(under)]) == under and f.op == "write"]


class _Book:
    """The ws server's book, for the session pipe: a tab for every sid, the ones a test holds by name."""

    def __init__(self) -> None:
        self.tabs: dict[str, _Tab] = {}
        self.anyone = _Tab()
        #: Where the pipe listens, once the module's space is up.
        self.at = ""

    def session(self, sid: str) -> _Tab:
        return self.tabs.get(sid, self.anyone)


#: The module's web: every tab answers.
_BOOK = _Book()


@pytest_asyncio.fixture(loop_scope="module", scope="module")
async def space():
    data = _DATA
    # The web first: nav names where it answers in every run it adds.
    pipe = SessionPipe("127.0.0.1:0")
    pipe._web = _BOOK
    pipe._server = await asyncio.start_server(pipe._serve, "127.0.0.1", 0)
    _BOOK.at = f"127.0.0.1:{pipe._server.sockets[0].getsockname()[1]}"
    loop = asyncio.get_running_loop()
    ready, done = loop.create_future(), asyncio.Event()
    stores = nu.With(*(nustd.kv.memory_navigator(tags=(s.root,)) for s in (WEB_STORE, CONN_STORE)))
    init = nustd.kv.atomic(WEB_STORE.init()) >> nustd.kv.atomic(CONN_STORE.init())
    held = nu.let(lambda _: nu.Noop(), _=_Hold(ready, done))
    body = nu.With(MADE_STORE, stores, body=init >> nu.Race(nav(_BOOK.at), held))
    task = asyncio.create_task(
        nu.arun(kernel_open(body, data=data, name=NAME, spares=0, selectors=SELECTORS))
    )
    waiting = asyncio.ensure_future(asyncio.shield(ready))
    finished, _ = await asyncio.wait({waiting, task}, timeout=30, return_when="FIRST_COMPLETED")
    if task in finished:
        task.result()
    k = Kernel(await waiting, done, task, data, owned=True)
    yield k
    await k.close()
    await pipe.acleanup()


async def web_plane(k: Kernel, *progs: str, classes: tuple[str, ...] = ()) -> tuple[str, list[str]]:
    """A plane the plane viewer draws: core prog, ``web`` class, a cell per prog with the ``ui`` fabric."""
    p = await k.made(nuspace.plane.add(ROOT, ASYNC, classes=["web"], id_into=MADE))
    cells = [
        await k.made(nuspace.cell.add(p, c, fabrics=["ui"], classes=list(classes), id_into=MADE))
        for c in progs
    ]
    return p, cells


async def open_slots(k: Kernel, sid: str, **slots: str) -> None:
    """``set_slots`` from ``slot=plane`` pairs, in the order given."""
    await k.do(web.set_slots(sid, list(slots), dict(slots)))


async def slot_run(k: Kernel, sid: str, slot: str, *, not_: str = "") -> str:
    """The run nav recorded for a slot, once it is one other than ``not_``."""
    read = web.Conn.connections[sid].slots[slot].run.fallback("")
    return await k.until(lambda: k.read(read), lambda r: r not in ("", not_), SLOW)


async def ended(k: Kernel, run: str) -> dict:
    return await k.until(
        lambda: k.read(Space.runs[run].extract()),
        lambda row: row.get("state") == "ended",
        SLOW,
    )


async def attempted(k: Kernel, run: str, *, not_: str = "") -> str:
    """The Run's current attempt, once one other than ``not_`` is running."""
    row = await k.until(
        lambda: k.read(Space.runs[run].extract()),
        lambda row: row.get("state") == "running" and row.get("attempt") not in ("", not_),
        SLOW,
    )
    return row["attempt"]


def _said(capsys, head: str) -> list[str]:
    """The lines printed since the last read that start with ``head``."""
    return [line for line in capsys.readouterr().out.splitlines() if line.startswith(head)]


def is_live(run: str) -> nu.Nu:
    return Space.run_indexes.live.contains(run)


def runs_of(plane: str) -> nu.Nu:
    """The ids of a plane's runs, add order."""
    ids = Space.run_indexes.history[plane].ids
    return nu.If(ids.exists(), nu.list(ids.keys()), nu.Literal([]))


def child(run: str, cell: str) -> nu.Nu:
    """The cell's own Run under ``run``, ``{}`` for none."""
    row = Space.runs[nuspace.run.child_of(run, cell)]
    return nu.If(row.exists(), row.extract(), nu.Literal({}))


def attempt(run: str, cell: str) -> nu.Nu:
    """The cell's current attempt under ``run``, ``""`` for none."""
    return Space.runs[nuspace.run.child_of(run, cell)].attempt.fallback("")


@module_loop
async def test_a_slot_opened_gets_its_own_run_in_its_tab(space):
    k = space
    p, _ = await web_plane(k, FOREVER)
    await k.do(web.open_tab("n1"))
    await k.do(web.open_tab("n2"))
    await open_slots(k, "n1", a=p)
    await open_slots(k, "n2", a=p)
    one, two = await slot_run(k, "n1", "a"), await slot_run(k, "n2", "a")
    assert one != two
    row = await k.read(Space.runs[one].extract())
    on = {"sid": "n1", "slot": "a", "plane": p, "address": _BOOK.at, "run": one}
    assert row["by"] == BY and row["env"] == {"web": on}
    await k.do(web.close_tab("n1"))
    await k.do(web.close_tab("n2"))
    await ended(k, one)
    await ended(k, two)


@module_loop
async def test_a_closed_tab_stops_its_own_runs_and_another_tabs_run_goes_on(space):
    k = space
    p, _ = await web_plane(k, FOREVER)
    await k.do(web.open_tab("ct1"))
    await k.do(web.open_tab("ct2"))
    await open_slots(k, "ct1", a=p)
    await open_slots(k, "ct2", a=p)
    one, two = await slot_run(k, "ct1", "a"), await slot_run(k, "ct2", "a")
    await k.do(web.close_tab("ct1"))
    await ended(k, one)
    assert await k.read(is_live(two)) is True
    await k.do(web.close_tab("ct2"))
    await ended(k, two)


@module_loop
async def test_one_plane_in_two_slots_is_two_runs_each_on_its_own_slot(space):
    k = space
    p, (c,) = await web_plane(k, PANE_OF)
    await k.do(web.open_tab("two"))
    await open_slots(k, "two", left=p, right=p)
    left, right = await slot_run(k, "two", "left"), await slot_run(k, "two", "right")
    assert left != right
    envs = [(await k.read(Space.runs[r].env)) for r in (left, right)]
    on = [
        {"sid": "two", "slot": slot, "plane": p, "address": _BOOK.at, "run": run}
        for slot, run in (("left", left), ("right", right))
    ]
    assert envs == [{"web": w} for w in on]

    # Each run's cell reads its own slot off its env.
    async def said(run: str) -> list[str]:
        return texts(await k.read(child(run, c)), "stdout")

    for run, slot in ((left, "left"), (right, "right")):
        await k.until(lambda run=run: said(run), lambda out, slot=slot: slot in out, SLOW)
    # A restart of one slot is a new attempt of its run and leaves the other's.
    first = await attempted(k, left)
    kept = await attempted(k, right)
    await k.do(web.restart_slot("two", "left"))
    await attempted(k, left, not_=first)
    assert await k.read(web.Conn.connections["two"].slots["left"].run) == left
    assert await k.read(web.Conn.connections["two"].slots["right"].run) == right
    assert await k.read(Space.runs[right].attempt) == kept
    assert await k.read(is_live(left)) is True
    assert await k.read(runs_of(p)) == [left, right]
    await k.do(web.close_tab("two"))
    await ended(k, left)
    await ended(k, right)


@module_loop
async def test_a_slot_closed_stops_its_run_and_the_tab_keeps_the_rest(space):
    k = space
    a, _ = await web_plane(k, FOREVER)
    b, _ = await web_plane(k, FOREVER)
    await k.do(web.open_tab("c1"))
    await open_slots(k, "c1", pa=a, pb=b)
    ra, rb = await slot_run(k, "c1", "pa"), await slot_run(k, "c1", "pb")
    # Started: a stop of a run still pending would end it revoked.
    await _started(k, ra)
    await open_slots(k, "c1", pb=b)
    assert (await ended(k, ra))["exit"] in ("interrupted", "killed")
    assert await k.read(is_live(rb)) is True
    await k.do(web.close_tab("c1"))
    await ended(k, rb)


@module_loop
async def test_a_restart_token_restarts_the_run_in_place(space):
    """A new attempt on the slot's one Run: no record made, the old attempt ended interrupted."""
    k = space
    p, _ = await web_plane(k, FOREVER)
    await k.do(web.open_tab("r1"))
    await open_slots(k, "r1", a=p)
    run = await slot_run(k, "r1", "a")
    first = await attempted(k, run)
    await k.do(web.restart_slot("r1", "a"))
    await attempted(k, run, not_=first)
    assert await k.read(web.Conn.connections["r1"].slots["a"].run) == run
    assert await k.read(runs_of(p)) == [run]
    assert await k.read(is_live(run)) is True
    rings = await k.read(nu.list(Space.runs[run].attempts))
    assert [a[0] for a in rings] == [first] and rings[0][3] == "interrupted"
    await k.do(web.close_tab("r1"))
    await ended(k, run)


@module_loop
async def test_a_finished_run_stays_finished(space):
    k = space
    p, _ = await web_plane(k, SET_42)
    await k.do(web.open_tab("f1"))
    await open_slots(k, "f1", a=p)
    run = await slot_run(k, "f1", "a")
    assert (await ended(k, run))["exit"] == "ok"
    await asyncio.sleep(1.0)
    assert await k.read(runs_of(p)) == [run]
    assert len(await k.read(nu.list(Space.runs[run].attempts))) == 1
    # A restart asks again: the same Run, a second attempt.
    await k.do(web.restart_slot("f1", "a"))
    await k.until(lambda: k.read(nu.Len(nu.list(Space.runs[run].attempts))), lambda n: n == 2, SLOW)
    assert (await ended(k, run))["exit"] == "ok"
    assert await k.read(runs_of(p)) == [run]
    await k.do(web.close_tab("f1"))


@module_loop
async def test_a_slot_whose_start_fails_waits_for_its_next_restart(space):
    k = space
    p, _ = await web_plane(k, FOREVER)
    q, _ = await web_plane(k, FOREVER)
    await k.do(web.open_tab("x1"))
    await open_slots(k, "x1", a=p)
    run = await slot_run(k, "x1", "a")
    await k.do(nuspace.cell.remove(nuspace.Cell.from_id(p)))
    await ended(k, run)
    # Restarting a removed plane's slot: it waits for the plane, nav goes on.
    await k.do(web.restart_slot("x1", "a"))
    await open_slots(k, "x1", a=p, b=q)
    await slot_run(k, "x1", "b")
    await k.do(web.close_tab("x1"))


@module_loop
async def test_a_cell_restart_in_a_live_run_asks_the_runs_prog_for_it(space):
    """The restart lands on the cell's own Run under the slot's run as its new token; its prog runs it again.

    The test prog runs each cell once, so the rerun itself is nuverse's to
    test (``test_core``: a restart runs one cell again).
    """
    k = space
    p, (c, other) = await web_plane(k, FOREVER, FOREVER)
    await k.do(web.open_tab("rc"))
    await open_slots(k, "rc", a=p)
    run = await slot_run(k, "rc", "a")
    await k.until(lambda: k.read(attempt(run, c)), bool, SLOW)
    kept = await k.until(lambda: k.read(attempt(run, other)), bool, SLOW)
    token = Space.runs[nuspace.run.child_of(run, c)].token.fallback("")
    await k.run(web.restart_cell("rc", "a", c))
    assert await k.read(token) != ""
    # The run goes on, the other cell untouched, nav asked for nothing.
    assert await k.read(is_live(run)) is True
    assert await k.read(attempt(run, other)) == kept
    assert await k.read(web.Conn.connections["rc"].slots["a"].run) == run
    await k.do(web.close_tab("rc"))
    await ended(k, run)


@module_loop
async def test_a_cell_restart_in_a_finished_slot_restarts_the_slot_in_place(space):
    k = space
    p, (c,) = await web_plane(k, SET_42)
    await k.do(web.open_tab("rf"))
    await open_slots(k, "rf", a=p)
    run = await slot_run(k, "rf", "a")
    await ended(k, run)
    await k.run(web.restart_cell("rf", "a", c))
    await k.until(lambda: k.read(nu.Len(nu.list(Space.runs[run].attempts))), lambda n: n == 2, SLOW)
    assert (await ended(k, run))["exit"] == "ok"
    assert await k.read(runs_of(p)) == [run]
    await k.do(web.close_tab("rf"))


@module_loop
async def test_closing_a_slot_right_after_opening_leaves_no_live_run(space):
    """A turn cancelled mid start still stops the run it made."""
    k = space
    p, _ = await web_plane(k, FOREVER)
    await k.do(web.open_tab("fl"))
    for _ in range(3):
        await open_slots(k, "fl", a=p)
        await open_slots(k, "fl")
    await k.do(web.close_tab("fl"))
    await asyncio.sleep(1.0)
    made = await k.read(runs_of(p))
    for run in made:
        row = await ended(k, run)
        assert row["by"] == BY
    live = await k.read(nu.list(Space.run_indexes.live.keys()))
    assert not set(made) & set(live)


@module_loop
async def test_an_explorer_slot_runs_nothing_until_its_plane_is_given_web(space):
    """A plane without the ``web`` class opens in the explorer: no run, even with a cell that draws."""
    k = space
    p, (c,) = await k.plane(FOREVER)
    await k.do(nuspace.cell.set_prog(c, FOREVER, fabrics=["ui"]))
    assert await k.read(web.viewer_of(p)) == web.VIEWER_EXPLORER
    await k.do(web.open_tab("h1"))
    await open_slots(k, "h1", a=p)
    await asyncio.sleep(1.0)
    read = web.Conn.connections["h1"].slots["a"].run.fallback("")
    assert await k.read(read) == ""
    assert await k.read(runs_of(p)) == []
    # The plane is given ``web`` while the slot is open: the plane viewer takes it, its run starts.
    await k.do(nuspace.cell.set_classes(p, ["web"]))
    assert await k.read(web.viewer_of(p)) == web.VIEWER_PLANE
    run = await slot_run(k, "h1", "a")
    await k.do(web.close_tab("h1"))
    await ended(k, run)


@module_loop
async def test_a_slots_viewer_override_reaches_nav(space):
    """A slot forced to the explorer runs nothing on a plane that draws itself; forced back, it runs.

    A slot listed with another viewer is a new slot: its old run stops, the
    new one follows the override.
    """
    k = space
    p, _ = await web_plane(k, FOREVER)
    assert await k.read(web.viewer_of(p)) == web.VIEWER_PLANE
    assert await k.read(web.viewer_of(p, "explorer")) == web.VIEWER_EXPLORER
    await k.do(web.open_tab("vo"))
    slots = web.Conn.connections["vo"].slots
    await k.do(web.set_slots("vo", ["a"], {"a": p}, {"a": "explorer"}))
    await asyncio.sleep(1.0)
    assert await k.read(slots["a"].run.fallback("")) == ""
    assert await k.read(runs_of(p)) == []
    # The override dropped: the rule says the plane draws itself, nav runs it.
    await k.do(web.set_slots("vo", ["a"], {"a": p}, {"a": ""}))
    run = await slot_run(k, "vo", "a")
    # Forced to the explorer again: a new slot, its run stopped, no new one.
    await k.do(web.set_slots("vo", ["a"], {"a": p}, {"a": "explorer"}))
    await ended(k, run)
    await asyncio.sleep(0.5)
    assert await k.read(runs_of(p)) == [run]
    await k.do(web.close_tab("vo"))


@module_loop
async def test_a_failed_plane_waits_for_its_restart_and_never_loops(space):
    k = space
    p, _ = await web_plane(k, RAISES)
    await k.do(web.open_tab("e1"))
    await open_slots(k, "e1", a=p)
    run = await slot_run(k, "e1", "a")
    # The plane's own prog returned; its cell failed: the slot reads both.
    row = await ended(k, run)
    assert row["exit"] == "ok" and row["failed_children"] != {}
    await asyncio.sleep(1.0)
    assert len(await k.read(nu.list(Space.runs[run].attempts))) == 1
    await k.do(web.restart_slot("e1", "a"))
    await k.until(lambda: k.read(nu.Len(nu.list(Space.runs[run].attempts))), lambda n: n == 2, SLOW)
    assert await k.read(runs_of(p)) == [run]
    await k.do(web.close_tab("e1"))


@module_loop
async def test_a_start_that_raises_is_said_once_by_its_slot_and_waits_for_a_restart(space, capsys):
    """The add refused (root never runs; ``set_slots`` refuses it, so its row is written by hand): said, never looped."""
    k = space
    await k.do(web.open_tab("sr"))
    row = web.Conn.connections["sr"].slots["refused"]
    capsys.readouterr()
    # Root given ``web`` by hand, so nav takes its slot for a plane viewer one and tries.
    await k.do(Space.nodes[ROOT].classes.set(["web"]))
    await k.do(row.plane.set(ROOT) >> row.restart.set("") >> row.opened.set("o1"))
    await asyncio.sleep(1.0)
    said = "nuspace nav refused: root does not run: its prog is a noop"
    assert _said(capsys, "nuspace nav refused") == [said]
    assert await k.read(row.run.fallback("")) == ""
    # A restart asks again, once.
    await k.do(web.restart_slot("sr", "refused"))
    await asyncio.sleep(1.0)
    assert _said(capsys, "nuspace nav refused") == [said]
    await k.do(web.close_tab("sr"))
    await k.do(Space.nodes[ROOT].classes.set([]))


@module_loop
async def test_a_restarted_slots_turn_is_ended_by_its_cancel_not_by_its_tab_closing(space):
    """A closed tab's row reads no token, which is not a new one: the turn stays until it is cancelled.

    A turn that ended on the close too would start the next one, which
    asks nothing for a slot with no row and leaves the stop to the cancel.
    The turn runs on a Conn of its own, so nav's fold holds no arm for it;
    its open's stop is :func:`slot`'s, so the run is stopped here by hand.
    """
    k = space
    p, _ = await web_plane(k, FOREVER)
    row = web.Conn.connections["tc"].slots["a"]
    restarted = row.plane.set(p) >> row.restart.set("rs1") >> row.opened.set("o1")
    recorded = nu.WaitUntil(
        nustd.kv.atomic(row.run.on_change()), nustd.kv.atomic(row.run.fallback("") != "")
    )
    closed = recorded >> nustd.kv.atomic(web.close_tab("tc")) >> nu.Delay(0.5)

    def turn(made: nu.ObjectRef, held: nu.ObjectRef) -> nu.Nu:
        args = (nu.Str("tc"), nu.Str("a"), nu.Str("o1"), nu.Str("rs1"), nu.Str(_BOOK.at))
        return _turn(*args, made, held)

    raced = nu.Race(nu.let(turn, made="", held="") >> MADE.set("ended"), closed >> MADE.set("held"))
    opened = nustd.kv.atomic(CONN_STORE.init()) >> nustd.kv.atomic(web.open_tab("tc") >> restarted)
    own = nustd.kv.memory_navigator(tags=(CONN_STORE.root,))
    await k.run(nu.With(own, body=opened >> raced))
    assert await k.run(MADE) == "held"
    (run,) = await k.read(runs_of(p))
    assert await k.read(Space.runs[run].by) == BY
    await k.do(nuspace.run.stop(run))
    await ended(k, run)


@module_loop
async def test_a_live_run_of_a_slot_that_is_gone_is_stopped_on_the_next_tab_change(space):
    """A run no arm holds (its arm's stop was cut): nav stops it from the store, and leaves an open slot's alone."""
    k = space
    p, _ = await web_plane(k, FOREVER)
    await k.do(web.open_tab("sw"))
    await open_slots(k, "sw", a=p)
    held = await slot_run(k, "sw", "a")
    env = {"web": {"sid": "no-such-tab", "slot": "a"}}
    left = await k.made(nuspace.run.add(nuspace.Cell.from_id(p), by=BY, env=env, into=MADE))
    # Any tab opening or closing is a pass.
    await k.do(web.open_tab("sw2"))
    # Interrupted, or revoked when the pass came before the kernel started it.
    assert (await ended(k, left))["exit"] in ("interrupted", "revoked")
    assert await k.read(is_live(held))
    await k.do(web.close_tab("sw2"))
    await k.do(web.close_tab("sw"))
    await ended(k, held)


@module_loop
async def test_an_arm_whose_slot_has_no_row_starts_nothing_and_says_nothing(space, capsys):
    """A tab closed as its slot's arm started: the arm reads no plane until it is cancelled."""
    k = space
    capsys.readouterr()
    await k.run(nu.Race(slot_arm("no-such-tab", "ghost", "o1", _BOOK.at), nu.Delay(1.0)))
    assert _said(capsys, "nuspace nav ghost") == []


@module_loop
async def test_a_tab_cell_run_with_no_web_fails_and_the_kernel_goes_on(space):
    """A cell on a tab whose run names an address nobody answers (its web gone) fails; the kernel goes on.

    The plane is headless, so only the cell draws: the env is nav's, the address in it dead.
    """
    k = space
    p = await k.made(nuspace.plane.add(ROOT, ASYNC, id_into=MADE))
    c = await k.made(nuspace.cell.add(p, SET_42, fabrics=["ui"], classes=["web"], id_into=MADE))
    env = {"web": {"sid": "nw-cell", "slot": "a", "plane": p, "address": _DEAD}}
    run = await k.start(p, env=env, by="test")
    assert (await ended(k, run))["failed_children"] == {c: True}
    row = await k.read(child(run, c))
    assert row["exit"] == EXIT_FAILED
    assert f"No web answers at {_DEAD}" in row["error"]
    # The kernel is untouched: the next run, on no tab, runs bare.
    again = await k.start(p)
    assert (await ended(k, again))["exit"] == "ok"


@module_loop
async def test_a_plane_on_a_tab_with_no_web_fails_its_run_and_the_kernel_goes_on(space):
    """A slot's run whose env names a web that is gone: the plane draws on its tab, so its run fails.

    The arm runs on a Conn of its own, at an address nobody answers, so nav's fold holds no arm for it.
    """
    k = space
    p, (c,) = await web_plane(k, SET_42)
    row = web.Conn.connections["nw-plane"].slots["a"]
    opened = nustd.kv.atomic(CONN_STORE.init()) >> nustd.kv.atomic(
        web.open_tab("nw-plane")
        >> row.plane.set(p)
        >> row.restart.set("r1")
        >> row.opened.set("o1")
    )
    recorded = nu.WaitUntil(
        nustd.kv.atomic(row.run.on_change()), nustd.kv.atomic(row.run.fallback("") != "")
    )
    kept = recorded >> MADE.set(nustd.kv.atomic(row.run))
    arm = nu.Race(slot_arm("nw-plane", "a", "o1", _DEAD), kept >> nu.Delay(SLOW))
    own = nustd.kv.memory_navigator(tags=(CONN_STORE.root,))
    task = asyncio.create_task(k.run(nu.With(own, body=opened >> arm)))
    try:
        run = await k.until(lambda: k.run(MADE), lambda r: r not in (p, c), SLOW)
        row_ = await ended(k, run)
        assert row_["exit"] == EXIT_FAILED
        assert f"No web answers at {_DEAD}" in row_["error"]
        assert row_["env"]["web"]["address"] == _DEAD
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    again = await k.start(p)
    assert (await ended(k, again))["exit"] == "ok"


async def _until(check: Callable[[], object], timeout: float = SLOW) -> None:
    """Poll ``check`` on this loop until it holds."""
    deadline = time.monotonic() + timeout
    while not check():
        assert time.monotonic() < deadline, "timed out"
        await asyncio.sleep(0.05)


@module_loop
async def test_a_cell_added_from_a_tab_to_an_empty_plane_draws_on_that_tab(space):
    """The web's add-cell path tags the cell ``web``: the slot's run wraps it in the tab's session."""
    from nuspace.web.device.connection import connection

    k = space
    tab = _Tab()
    _BOOK.tabs["dr1"] = tab
    task = asyncio.create_task(
        nu.arun(scan(["testing"]) >> connection(nu.Str("dr1")), k.ctx.bind(Session, tab))
    )
    try:
        p = await k.made(
            nuspace.plane.add(ROOT, serve.async_.SOURCE, classes=["web"], id_into=MADE)
        )
        await k.until(lambda: k.read(web.Conn.connections.contains("dr1")), bool, SLOW)
        slots = [{"slot": "a", "plane": p, "params": {}, "viewer": ""}]
        tab.notify(("shell",), {"event": "slots.open", "slots": slots})
        # An empty plane: nothing drawn, nothing tagged, until the tab adds a cell.
        await _until(lambda: tab.shipped("a", "set_slot"))
        tab.notify(
            ("space",),
            {"event": "create", "token": "t1", "parent": p, "kind": "cell"},
        )
        # The cell's id is the add's: the plane's one child.
        (c1,) = await k.until(lambda: k.read(nuspace.plane.children(p)), bool, SLOW)
        cell = await k.read(Space.nodes[c1].extract())
        assert cell["classes"] == ["web"] and cell["prog"] == PROGRAM
        # The slot's run serves: the cell starts in it, nothing restarted, and draws under it.
        run = await slot_run(k, "dr1", "a")
        await _until(lambda: tab.drawn("shell", "ui", "a", run, c1))
        (frame,) = [f for f in tab.drawn("shell", "ui", "a", run, c1) if f.ref[-1] == "out"]
        assert frame.payload == {"value": "Hello, cell!"}
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        del _BOOK.tabs["dr1"]


@module_loop
async def test_an_empty_serve_plane_runs_a_cell_someone_else_adds(space):
    """An empty plane open in a slot: its run waits live, a cell added by an op runs, the close interrupts it."""
    k = space
    p = await k.made(nuspace.plane.add(ROOT, serve.async_.SOURCE, classes=["web"], id_into=MADE))
    await k.do(web.open_tab("e1"))
    await open_slots(k, "e1", a=p)
    run = await slot_run(k, "e1", "a")
    await _started(k, run)
    await asyncio.sleep(0.5)
    assert await k.read(is_live(run)) is True
    # Not from this tab: an op anywhere adds the first cell.
    c = await k.made(nuspace.cell.add(p, SET_42, fabrics=["ui"], id_into=MADE))
    exit_ = Space.runs[nuspace.run.child_of(run, c)].exit.fallback("")
    assert await k.until(lambda: k.read(exit_), bool, SLOW) == "ok"
    assert await k.read(is_live(run)) is True
    assert await k.read(runs_of(p)) == [run]
    await open_slots(k, "e1")
    assert (await ended(k, run))["exit"] == "interrupted"
    await k.do(web.close_tab("e1"))


@module_loop
async def test_a_plane_draws_its_planeref_and_its_plain_child_stays_headless(space):
    """The plane's prog draws at ``shell/ui/<slot>/<run>/<plane>``; a child with no ``web`` in its process finds no session."""
    k = space
    tab = _Tab()
    _BOOK.tabs["hd1"] = tab
    try:
        p = await k.made(nuspace.plane.add(ROOT, DRAWS_ITSELF, classes=["web"], id_into=MADE))
        c = await k.made(nuspace.cell.add(p, DRAWS_BARE, fabrics=["ui"], id_into=MADE))
        await k.do(web.open_tab("hd1"))
        await open_slots(k, "hd1", a=p)
        run = await slot_run(k, "hd1", "a")
        await ended(k, run)
        (painted,) = tab.drawn("shell", "ui", "a", run, p)
        assert tuple(painted.ref) == ("shell", "ui", "a", run, p)
        assert painted.payload == {"protocol": 3}
        assert painted.chain[-1][1] == "Plane"
        # The child drew nothing anywhere: its bare write had no session to reach.
        row = await k.read(child(run, c))
        assert row["exit"] == EXIT_FAILED
        assert "Session" in row["error"]
        assert [f for f in tab.frames if "leak" in tuple(f.ref)] == []
        assert [f for f in _BOOK.anyone.frames if "leak" in tuple(f.ref)] == []
        await k.do(web.close_tab("hd1"))
    finally:
        del _BOOK.tabs["hd1"]


@module_loop
async def test_closing_leaves_no_workers(space):
    """Last in the module: the space closed with nav in it leaves no carrier up."""
    k = space
    p, _ = await web_plane(k, FOREVER)
    await k.do(web.open_tab("w1"))
    await open_slots(k, "w1", a=p)
    await slot_run(k, "w1", "a")
    await k.close()
    deadline = time.monotonic() + 5
    while workers_named(NAME) and time.monotonic() < deadline:
        await asyncio.sleep(0.05)
    assert workers_named(NAME) == []


# --- nav across kernels ------------------------------------------------------------------
#
# nav in one context with the stores, and a kernel in a task of its own on the
# same files, started and stopped under it, as local runs them in two processes.


class _Up:
    """A kernel on the stores at ``data``, run in a task of its own until :meth:`down`."""

    def __init__(self, data: str, term: nu.Nu, name: str) -> None:
        loop_ = asyncio.get_running_loop()
        self.ready, self.done = loop_.create_future(), asyncio.Event()
        init = nu.With(navigators(data), kernel.bound(SELECTORS))
        pool = worker_pool(nu.Literal(init), name=name, spares=0, grace=2.0)
        held = nu.let(lambda _: nu.Noop(), _=_Hold(self.ready, self.done))
        body = nu.Race(term, nu.With(MADE_STORE, body=held))
        opened = nu.With(navigators(data), pool, kernel.bound(SELECTORS), body=body)
        self.task = asyncio.create_task(nu.arun(opened))

    async def up(self) -> None:
        waiting = asyncio.ensure_future(asyncio.shield(self.ready))
        finished, _ = await asyncio.wait(
            {waiting, self.task}, timeout=30, return_when="FIRST_COMPLETED"
        )
        if self.task in finished:
            self.task.result()

    async def down(self) -> None:
        self.done.set()
        await asyncio.wait_for(self.task, 15)


def _mounted(data: str) -> nu.Bind:
    """Local's mount of the data dir at ``data``: the notification server's dir is a path on it."""
    return nustd.fs.mount(data, tag=DATA)


async def _nav_alone(data: str) -> Kernel:
    """nav and the stores at ``data``, no kernel: run ops through it as through a kernel."""
    loop_ = asyncio.get_running_loop()
    ready, done = loop_.create_future(), asyncio.Event()
    mem = nu.With(*(nustd.kv.memory_navigator(tags=(s.root,)) for s in (WEB_STORE, CONN_STORE)))
    init = init_stores() >> nustd.kv.atomic(WEB_STORE.init()) >> nustd.kv.atomic(CONN_STORE.init())
    held = nu.let(lambda _: nu.Noop(), _=_Hold(ready, done))
    body = nu.With(MADE_STORE, mem, body=init >> nu.Race(nav(_DEAD), held))
    task = asyncio.create_task(
        nu.arun(nu.With(_mounted(data), binding.served(), navigators(data), body=body))
    )
    waiting = asyncio.ensure_future(asyncio.shield(ready))
    finished, _ = await asyncio.wait({waiting, task}, timeout=30, return_when="FIRST_COMPLETED")
    if task in finished:
        task.result()
    return Kernel(await waiting, done, task, data)


async def _started(k: Kernel, run: str) -> None:
    started = Space.runs[run].started_at.exists()
    await k.until(lambda: k.read(started), bool, SLOW)


async def _asks_again(tmp_path, first: nu.Nu, why: str) -> None:
    """A slot's run ended by kernel ``first`` going away, as ``why``: nav restarts it in place, the next kernel begins it."""
    data = str(tmp_path / "data")
    (tmp_path / "data" / "store").mkdir(parents=True)
    k = await _nav_alone(data)
    try:
        p, _ = await web_plane(k, FOREVER)
        await k.do(web.open_tab("k1"))
        await open_slots(k, "k1", a=p)
        run = await slot_run(k, "k1", "a")
        one = _Up(data, first, f"{NAME}-one")
        await one.up()
        held = await attempted(k, run)
        await one.down()
        if why == LEFT_OVER:
            # A crash ends nothing: the run is left running, for the next kernel's reap.
            assert await k.read(Space.runs[run].state) == "running"
        else:
            # Ended by the close, then restarted by nav: pending, its last end kept.
            row = await k.until(
                lambda: k.read(Space.runs[run].extract()),
                lambda r: r.get("ended_at") is not None and r.get("state") == "pending",
                SLOW,
            )
            assert row["error"] == why
        two = _Up(data, kernel.driver(), f"{NAME}-two")
        await two.up()
        try:
            await attempted(k, run, not_=held)
            (last,) = await k.read(nu.list(Space.runs[run].attempts))
            assert last[0] == held
            assert last[3] == (EXIT_LOST if why == LEFT_OVER else "interrupted")
            assert await k.read(web.Conn.connections["k1"].slots["a"].run) == run
            assert await k.read(runs_of(p)) == [run]
            await k.do(web.close_tab("k1"))
            await ended(k, run)
        finally:
            await two.down()
    finally:
        await k.close()


async def test_nav_asks_again_after_a_kernel_close(tmp_path):
    await _asks_again(tmp_path, kernel.driver(), CLOSED)


async def test_nav_asks_again_after_a_reap(tmp_path):
    # Reap and the loop, no close: going down is a crash.
    await _asks_again(tmp_path, kernel.reap() >> loop(), LEFT_OVER)
