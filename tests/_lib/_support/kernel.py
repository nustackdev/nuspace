"""The kernel harness and programs shared by the kernel, system plane and host tests.

One kernel held open on the test's loop, headless, with real carriers: the
Space and State stores on sqlite with a private notification server, then
the kernel's mp pool whose carriers open the same stores, and the
dispatcher. Run ops against it, read the store, wait until the kernel has
made something true.

By default the kernel is reap and its loop only: no ``/.init``, no stamp,
and no close, so a test closing it leaves what was live as a crash would.
``driver=True`` runs ``nuspace.kernel.driver`` instead, the whole life an
assembly runs.

Planes take one of two test progs over the kernel contract
(:mod:`_support.once`: every child once, no reconcile): :data:`ASYNC`,
every cell a task in the run's one process; :data:`MP`, every cell in a
process of its own. Every cell is a child Run of the plane's Run. The real composition (``parallel.serve.*``,
``parallel.once.*``: reconcile, restarts, isolation) is nuverse's, tested there.

The stores are opened here, not through an assembly: the kernel needs only
them, the pool and :func:`nuspace.kernel.bound` around it.
"""

from __future__ import annotations

import asyncio
import multiprocessing
import shutil
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import nu
import nuspace
import nustd.fs
import nustd.kv
from _support.made import MADE, MADE_STORE
from nu.lang import ScalarQuery
from nuspace import kernel
from nuspace.kernel.dispatch import loop
from nuspace.shapes import ROOT, STATE_ENDED, STATE_RUNNING, Space
from nuspace.shapes.stores import CORE as STORES_CORE
from nuspace.space.blocks.workers import worker_context, worker_pool
from nuspace.space.local import binding
from nuspace.space.local.layout import DATA


if TYPE_CHECKING:
    from collections.abc import Callable


# --- Programs ------------------------------------------------------------------

#: Every cell once, a task in the run's one process.
ASYNC = """
from _support.once import once

out = once()
"""

#: Every cell once, on a carrier of its own, below the run's.
MP = """
from _support.once import once

out = once(own=True)
"""

#: The test progs by their short names.
CORE = {"async": ASYNC, "mp": MP}

_HEAD = """
import nu
import nustd.kv
import nuspace

class Tick(nu.Shape):
    n = nustd.kv.IntRef.slot()
    s = nustd.kv.StrRef.slot()

def out():
"""


class Tick(nu.Shape):
    """The state the test programs keep, read back from the host."""

    n = nustd.kv.IntRef.slot()
    s = nustd.kv.StrRef.slot()


def prog(*lines: str) -> str:
    """A program with ``Tick`` declared, whose ``out`` runs ``lines``."""
    return _HEAD + "".join(f"    {line}\n" for line in lines)


SET_42 = prog(
    "return nuspace.atomic(nuspace.Cell.from_entry(nuspace.Here.cell).state(Tick).n.set(42))"
)
RAISES = prog('raise ValueError("boom")')
FOREVER = prog('print("built")', 'return nu.print("tick") >> nu.ForeverDo(nu.Delay(0.05))')
READS_TAG = prog(
    "from _support.kernel_selectors import Tag",
    "return nuspace.atomic(nuspace.Cell.from_entry(nuspace.Here.cell).state(Tick).s.set(Tag.value))",
)
#: Writes its own path into ``Tick.s``, then ticks forever: the test sees where it ran from.
PATH = prog(
    "from nuspace.utils.tree import path_of",
    "mine = nuspace.Cell.from_entry(nuspace.Here.cell).state(Tick).s",
    "path = nuspace.atomic(mine.set(path_of(nuspace.Here.cell)))",
    "return path >> nu.ForeverDo(nu.Delay(0.05))",
)
#: Holds its worker's loop, so it never hears an interrupt.
BLOCKS = prog(
    "from _support.actions import Block",
    "set_n = nuspace.atomic(nuspace.Cell.from_entry(nuspace.Here.cell).state(Tick).n.set(1))",
    "return set_n >> nu.let(lambda _: nu.Noop(), _=Block(60))",
)
#: Writes its process id into ``Tick.n``, then ticks forever: the test finds the leaf's process.
PID = prog(
    "import os",
    "pid = nuspace.atomic(nuspace.Cell.from_entry(nuspace.Here.cell).state(Tick).n.set(os.getpid()))",
    "return pid >> nu.ForeverDo(nu.Delay(0.05))",
)
#: Takes its own worker process down, a moment in.
CRASHES = prog(
    "from _support.actions import Crash",
    "return nu.Delay(0.3) >> nu.let(lambda _: nu.Noop(), _=Crash(3))",
)


# --- The stores -----------------------------------------------------------------

#: The core stores, as the kernel reads them.
STORES = STORES_CORE


def navigators(data: str) -> nu.With:
    """Every core store under ``data``, notified through its server, as any process opens them.

    Local's mount of the data dir first: local's bindings ask it for every path.
    """
    mount = nustd.fs.mount(data, tag=DATA, create=False)
    return nu.With(mount, binding.stores([s.root for s in STORES]))


def init_stores() -> nu.Nu:
    """Every core store's fixed containers, made where missing: one commit per store, then live's."""
    stores = (nustd.kv.atomic(s.init()) for s in STORES)
    return nu.Sequential(*stores, nustd.kv.atomic(kernel.seed_live()))


def kernel_open(
    body: nu.Nu,
    *,
    data: str,
    name: str = "nuspace-test",
    spares: int = 0,
    grace: float = 2.0,
    blobs: nu.Bind | None = None,
    driver: bool = False,
    selectors: tuple = (),
) -> nu.With:
    """The kernel open on the space whose data dir is ``data``, beside ``body``.

    The open's order: server and stores, the containers, reap;
    then the pool (spare carriers, each opening the stores itself), the
    selectors, and inside them the dispatcher racing ``body``. Reap needs no
    carrier, so nothing is spawned before it. ``blobs``, a blob store spec,
    is bound in the kernel and in every carrier, the carriers through
    :func:`~nuspace.space.blocks.workers.worker_context`; ``selectors``
    (``nuspace.selector.ordered`` pairs) likewise. ``driver`` runs
    ``nuspace.kernel.driver`` in place of reap and the loop.
    """
    (Path(data) / "store").mkdir(parents=True, exist_ok=True)
    held = () if blobs is None else (blobs,)
    mount = nustd.fs.mount(data, tag=DATA)
    served = nu.With(mount, binding.served(), navigators(data), *held)
    if blobs is None:
        init = nu.With(navigators(data), kernel.bound(selectors))
    else:
        init = worker_context(navigators(data), blobs, selectors=selectors)
    pool = worker_pool(nu.Literal(init), name=name, spares=spares, grace=grace)
    if driver:
        drivers = nu.With(pool, kernel.bound(selectors), body=nu.Race(kernel.driver(), body))
        return nu.With(served, body=init_stores() >> drivers)
    drivers = nu.With(pool, kernel.bound(selectors), body=nu.Race(loop(), body))
    return nu.With(served, body=init_stores() >> kernel.reap() >> drivers)


# --- The harness ------------------------------------------------------------------


class _Hold(ScalarQuery):
    """Hands the host context to ``opened``, then waits for ``done``."""

    def __init__(self, opened: asyncio.Future, done: asyncio.Event) -> None:
        super().__init__()
        self.opened = opened
        self.done = done

    def _acompile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        opened, done = self.opened, self.done

        async def athunk(rt: object) -> object:
            opened.set_result(rt.ctx)
            await done.wait()

        return athunk


@dataclass
class Kernel:
    """An open kernel: run ops against it, read the store, wait for the kernel."""

    ctx: nu.Context
    done: asyncio.Event
    task: asyncio.Task
    data: str
    #: Whether the data dir is the harness's own, made for this kernel: removed at close.
    owned: bool = False

    async def run(self, term: nu.Nu) -> object:
        value, _ = await nu.arun(term, self.ctx)
        return value

    async def read(self, term: nu.Nu) -> object:
        return await self.run(nuspace.atomic(term))

    async def do(self, term: nu.Nu) -> object:
        """``term`` in one commit: ``nuspace.atomic``."""
        return await self.run(nuspace.atomic(term))

    async def made(self, term: nu.Nu) -> object:
        """Run ``term``, an op given ``into=MADE``, in one commit, and read what it set there."""
        await self.do(term)
        return await self.run(MADE)

    async def until(
        self, read: Callable[[], object], pred: Callable[[object], bool], timeout: float = 4.0
    ) -> object:
        """Call ``read`` (a coroutine function) until ``pred`` holds on it, or fail with the last value."""
        deadline = time.monotonic() + timeout
        while True:
            value = await read()
            if pred(value):
                return value
            if time.monotonic() > deadline:
                msg = f"timed out waiting, last read: {value!r}"
                raise AssertionError(msg)
            await asyncio.sleep(0.05)

    async def row(self, run: str) -> dict:
        """A Run as a dict: its record and its child Runs, by cell, as ``cells`` (cell order).

        Each child carries its ``key`` (its cell) and its ``id``. Test only.
        """
        rec = await self.read(Space.runs[run].extract())
        kids = rec.get("children") or {}
        cells = []
        for cell in sorted(kids):
            held = await self.read(Space.runs[kids[cell]].extract())
            cells.append({"key": cell, "id": kids[cell], **held})
        return {"id": run, **rec, "cells": cells}

    async def run_row(self, run: str, pred: Callable[[dict], bool], timeout: float = 4.0) -> dict:
        """The run as :meth:`row` reads it, until ``pred`` holds on it."""
        return await self.until(lambda: self.row(run), pred, timeout)

    async def live(self) -> dict:
        """``run_indexes``, whole. Test only."""
        return await self.read(Space.run_indexes.extract())

    async def plane(
        self, *progs: str, core: str = "async", prog: str | None = None, parent: str = ROOT
    ) -> tuple[str, list[str]]:
        """A plane with a core prog (``core`` names it: ``async`` or ``mp``) and a cell per prog: its id and its cells' ids."""
        src = CORE[core] if prog is None else prog
        p = await self.made(nuspace.plane.add(parent, src, id_into=MADE))
        return p, [await self.made(nuspace.cell.add(p, c, id_into=MADE)) for c in progs]

    async def start(self, cell: str, **kwargs: object) -> str:
        """A run of ``cell`` asked for: its id."""
        return await self.made(nuspace.run.add(nuspace.Cell.from_id(cell), into=MADE, **kwargs))

    async def close(self) -> None:
        if not self.task.done():
            self.done.set()
            await asyncio.wait_for(self.task, 15)
        if self.owned:
            shutil.rmtree(self.data, ignore_errors=True)


def ended(row: dict) -> bool:
    """A Run row that has ended."""
    return row.get("state") == STATE_ENDED


def live(row: dict) -> bool:
    """A Run row with a live attempt."""
    return row.get("state") == STATE_RUNNING


def cell_of(row: dict, cell: str) -> dict:
    """The child Run of ``cell`` in a Run row, ``{}`` when none."""
    mine = [c for c in row.get("cells", []) if c["key"] == cell]
    return mine[-1] if mine else {}


def only_cell(row: dict) -> dict:
    """The one child Run of a Run row."""
    (cr,) = row["cells"]
    return cr


def texts(row: dict, stream: str | None = None) -> list[str]:
    """The text of each output entry of a Run row, of ``stream`` only when given."""
    return [text for _, s, text in row.get("out") or [] if stream is None or s == stream]


def workers_named(prefix: str) -> list:
    """Pool carriers still up under ``prefix``, direct children: each runs titled ``nu:{prefix}-{id}``."""
    return [p for p in multiprocessing.active_children() if p.name.startswith(f"nu:{prefix}")]


async def opened(
    name: str = "nuspace-test", *, data: str | None = None, **kwargs: object
) -> Kernel:
    """A kernel open on this loop, held until :meth:`Kernel.close`. ``data`` None is a fresh dir."""
    owned = data is None
    data = data or tempfile.mkdtemp(prefix="nuspace-kernel-")
    loop = asyncio.get_running_loop()
    ready, done = loop.create_future(), asyncio.Event()
    hold = nu.With(MADE_STORE, body=nu.let(lambda _: nu.Noop(), _=_Hold(ready, done)))
    task = asyncio.create_task(nu.arun(kernel_open(hold, data=data, name=name, **kwargs)))
    waiting = asyncio.ensure_future(asyncio.shield(ready))
    finished, _ = await asyncio.wait({waiting, task}, timeout=30, return_when="FIRST_COMPLETED")
    if task in finished:
        task.result()
    ctx = await waiting
    return Kernel(ctx, done, task, data, owned=owned)
