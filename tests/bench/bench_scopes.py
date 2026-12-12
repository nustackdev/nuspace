"""Scopes benchmark: what an op costs on a plane of N cells, and what one action wakes.

Not a test. The file name keeps pytest from collecting it. Run it by hand and
compare its tables across changes to what nuspace watches::

    .venv/bin/python tests/bench/bench_scopes.py                 # N = 100, 1000
    .venv/bin/python tests/bench/bench_scopes.py --sizes 100 --part ops

Stores are the space's sqlite files in a temp dir, held open in this process,
notified in process (the counts match the redis notifier's). Reads are
storage gets and scans, counted by ``_support.meter``.

Parts:
    ops     each op in its own commit on plane ``p`` (N cells, 3 child planes
            first): median ms of 5 and reads per op.
    wakes   one tab (``FakeSession``) with panes on web planes ``pa`` (N
            cells) and ``pb`` (3 cells), both on a desk, and ``pa`` run in
            process under ``parallel.serve.async`` (its cells park), the pane
            on ``pa`` following that run. The panes' open: seconds until every
            cell of ``pa`` has shipped its row, frames and reads until it
            settles. Per action: frames shipped per feed, supervise passes,
            execs restarted, reads, and the time until nothing moves for
            ``QUIET`` seconds.
    tail    one pane on web plane ``pt`` (N cells that run once and end),
            run in process under a tail prog driving its newest 20
            (``_support.tail``), the pane following that run. The open:
            frames, reads, the cells whose row shipped and the cell arms
            (``set_cell_status``) until it settles. Per action (a keystroke
            in a driven cell, a write to an undriven one, a cell added, which
            moves the window): frames shipped and reads. A pane loads only
            what the prog drives, so all of it should be flat in N.
"""

from __future__ import annotations

import argparse
import asyncio
import inspect
import os
import statistics
import sys
import tempfile
import time
from pathlib import Path


os.environ.setdefault("NUSPACE_TESTING", "1")
os.environ.setdefault("NUSPACE_TELEMETRY", "0")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "_lib"))

from _support.made import MADE_STORE
from _support.meter import METER

import nu
import nuspace
import nustd.kv
import nustd.redis.server
from nu.lang import ScalarQuery
from nuspace.kernel import seed_live
from nuspace.shapes import ROOT, Space
from nuspace.shapes.stores import SPACE_STORE, STATE_STORE
from nuspace.space.local.layout import STORES as PLACES
from nuspace.web.stores import CONN_STORE, WEB_STORE


#: A plane's prog that runs no cell.
NOOP = "def out():\n    return nu.Noop()\n"

#: A cell that stays live once started.
PARKS = "def out():\n    return nu.Park()\n"

#: Nothing moved for this long: the action settled.
QUIET = 0.3

#: An action that has not settled by then is cut and marked.
CAP = 30.0

STORES = (SPACE_STORE, STATE_STORE, WEB_STORE, CONN_STORE)


# --- stores held open ------------------------------------------------------------------


class _Hold(ScalarQuery):
    def __init__(self, opened, done) -> None:
        super().__init__()
        self.opened = opened
        self.done = done

    def _acompile(self, nid, children):
        opened, done = self.opened, self.done

        async def athunk(rt):
            opened.set_result(rt.ctx)
            await done.wait()

        return athunk


class REDIS:
    """Whether the stores notify through a private valkey (``--redis``), as production does."""

    on = False


class Space_:
    """The four stores on sqlite under a temp dir, open while the bench runs."""

    def __init__(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="bench-scopes-"))
        self.ctx = None

    async def __aenter__(self):
        loop = asyncio.get_running_loop()
        opened, self.done = loop.create_future(), asyncio.Event()
        if REDIS.on:
            # A private valkey on a unix socket, as local's infra starts one.
            rd = self.root / "redis"
            rd.mkdir(parents=True, exist_ok=True)
            url = nustd.redis.server.url_for(str(rd))
            navs = [nustd.redis.server.server(str(rd))] + [
                nustd.kv.sqlite_navigator_redis(
                    str(self.root / PLACES[s.root].file),
                    tags=(s.root,),
                    redis_url=url,
                    channel_prefix=PLACES[s.root].channel,
                )
                for s in STORES
            ]
        else:
            navs = [
                nustd.kv.sqlite_navigator(str(self.root / PLACES[s.root].file), tags=(s.root,))
                for s in STORES
            ]
        (self.root / "store").mkdir(parents=True, exist_ok=True)
        (self.root / "devices" / "web").mkdir(parents=True, exist_ok=True)
        self.held = asyncio.create_task(
            nu.arun(nu.With(*navs, MADE_STORE, body=_Hold(opened, self.done)))
        )
        self.ctx = await opened
        inits = [nustd.kv.atomic(s.init()) for s in STORES]
        await self.run(nu.Sequential(*inits, nustd.kv.atomic(seed_live())))
        return self

    async def __aexit__(self, *exc):
        self.done.set()
        await self.held

    async def run(self, term):
        value, _ = await nu.arun(term, self.ctx)
        return value

    async def do(self, term):
        return await self.run(nuspace.atomic(term))


def _cells(plane: str, n: int, prog: str = "x = 1"):
    add = lambda i: nuspace.cell.add(  # noqa: E731
        plane, prog, name=f"m{i:05d}", fabrics=[], skip_validation=True
    )
    return nuspace.atomic(nu.Sequential(*[add(i) for i in range(n)]))


def _plane(parent: str, pid: str, name: str, prog: str = NOOP, **kw):
    from _support import fixed

    return fixed.plane(parent, prog, id=pid, name=name, skip_validation=True, **kw)


async def _timed(space, term, runs=5) -> tuple[float, int]:
    """Median ms and median reads of ``term``, each run its own commit."""
    times, reads = [], []
    for _ in range(runs):
        before = METER.reads
        start = time.perf_counter()
        await space.run(term() if callable(term) else term)
        times.append((time.perf_counter() - start) * 1000)
        reads.append(METER.reads - before)
    return statistics.median(times), int(statistics.median(reads))


# --- part: ops --------------------------------------------------------------------------


async def bench_ops(n: int) -> list[tuple[str, float, int]]:
    from nuspace.web.ui.sidebar.feed import branch
    from nuspace.web.ui.viewer.feed import plane_facts

    async with Space_() as space:
        await space.do(_plane(ROOT, "p", "p"))
        for i in range(3):
            await space.do(_plane("p", f"k{i}", f"k{i}"))
        await space.run(_cells("p", n))
        listed = Space.entries["p"].children
        first = await space.run(nuspace.atomic(listed.first()))
        flip = iter(range(10**6))
        cell = nuspace.Cell.from_id(first)
        out = []

        async def row(label, term, runs=5):
            ms, reads = await _timed(space, term, runs)
            out.append((label, ms, reads))

        await row(
            "cell.add",
            lambda: nuspace.atomic(
                nuspace.cell.add("p", "x = 1", fabrics=[], skip_validation=True)
            ),
        )
        await row(
            "plane.add", lambda: nuspace.atomic(nuspace.plane.add("p", NOOP, skip_validation=True))
        )
        await row("rename", lambda: nuspace.atomic(nuspace.cell.rename(cell, f"r{next(flip)}")))
        await row(
            "move (to end)",
            lambda: nuspace.atomic(nuspace.cell.move(nuspace.Cell.from_id(nu.Str(listed.first())))),
        )
        await row(
            "remove + restore",
            lambda: (
                nuspace.atomic(nuspace.cell.remove(cell))
                >> nuspace.atomic(nuspace.cell.restore(cell))
            ),
        )
        await row("children walk", nuspace.atomic(nuspace.plane.children("p").len()))
        await row("child_planes", nuspace.atomic(nuspace.plane.child_planes("p").len()))
        await row("tail 30", nuspace.atomic(nu.List(nu.list(listed.reversed_keys(limit=30))).len()))
        await row("plane_facts", nuspace.atomic(plane_facts("p")))
        if "counted" in inspect.signature(plane_facts).parameters:  # before the pane rework
            await row("plane_facts (uncounted)", nuspace.atomic(plane_facts("p", counted=False)))
        await row("sidebar branch", nuspace.atomic(branch("p").len()))
        return out


# --- part: wakes -------------------------------------------------------------------------


class Passes:
    """Supervise passes, counted by an identity atom spliced into its children read."""

    count = 0


@nu.host
def _counted(value):
    Passes.count += 1
    return value


class ChildWakes:
    """Supervise's per-child key reads, counted the same way in its one child read."""

    count = 0


@nu.host
def _child_counted(value):
    ChildWakes.count += 1
    return value


def _splice_pass_counter() -> None:
    import nuverse.progs.blocks.reconcile as reconcile

    original = reconcile.listed
    reconcile.listed = lambda: nu.List(_counted(original()))
    if hasattr(reconcile, "item"):
        one = reconcile.item
        reconcile.item = lambda child, below: _child_counted(one(child, below))


def _link(plane: str) -> dict:
    return {"kind": "plane", "original": {"plane": plane, "params": {}}}


async def _until(check, timeout: float = CAP) -> bool:
    deadline = time.monotonic() + timeout
    while not check():
        if time.monotonic() > deadline:
            return False
        await asyncio.sleep(0.01)
    return True


async def _settle(session) -> tuple[float, bool]:
    """Seconds until frames, passes and reads stop moving for ``QUIET``; False when cut at ``CAP``."""
    start = time.monotonic()
    seen = None
    while time.monotonic() - start < CAP:
        now = (len(session.frames), Passes.count, ChildWakes.count, METER.reads)
        if now == seen:
            return time.monotonic() - start - QUIET, True
        seen = now
        await asyncio.sleep(QUIET)
    return CAP, False


def _attempts(rows) -> dict:
    return {k: v.get("attempt") for k, v in (rows or {}).items()}


async def bench_wakes(n: int) -> tuple[list, dict]:
    from _support.roles import install_roles
    from _support.session import FakeSession
    from nuverse.progs.parallel import serve

    from nuspace.kernel.body import cell_body
    from nuspace.web.ops.specs import scan
    from nuspace.web.server.device import connection
    from nuspace.web.server.driver import ensure_favorites
    from nuspace.web.shapes import Conn
    from nustd.ui.core.session import Session

    _splice_pass_counter()
    async with Space_() as space:
        await space.run(install_roles())
        await space.run(ensure_favorites())
        await space.do(_plane(ROOT, "top", "Top"))
        await space.do(_plane("top", "pa", "PA", prog=serve.async_.SOURCE, classes=["web"]))
        await space.do(_plane("top", "pb", "PB", classes=["web"]))
        await space.run(_cells("pa", n, PARKS))
        await space.run(_cells("pb", 3))
        cells = await space.run(nuspace.atomic(nuspace.plane.children("pa")))

        # supervise of pa, in process
        await space.run(nuspace.atomic(nuspace.run.add(nuspace.Cell.from_id("pa"), into=_made())))
        run = await space.run(_made())
        await space.do(nuspace.run.start(run, carrier={}))
        started = time.monotonic()
        body = asyncio.create_task(nu.arun(cell_body(["root", "top", "pa"], run=run), space.ctx))
        live = Space.execs[run].live
        ok = await _wait_live(space, live, n)
        startup = {
            "supervise start (s)": round(time.monotonic() - started, 2),
            "all live": ok,
            "passes": Passes.count,
            "child wakes": ChildWakes.count,
        }

        # one tab
        session = FakeSession()
        ctx = space.ctx.bind(Session, session)
        tab = asyncio.create_task(nu.arun(scan(["testing"]) >> connection(nu.Str("s1")), ctx))
        await _until(lambda: session.writes("set_branch"))
        await _settle(session)
        planes = {"xa": "pa", "xb": "pb"}
        open_frames, open_reads = len(session.frames), METER.reads
        opened_at = time.monotonic()
        session.notify(
            ("viewer", "ops", "planes.open"),
            {"pane_ids": list(planes), "planes": planes, "params": {}},
        )
        # The pane follows supervise's run, as nav's run would be (the open resets it first).
        await _until(lambda: session.pane("xa", "set_order"))
        await space.do(Conn.connections["s1"].panes["xa"].run.set(run))
        drawn = await _until(lambda: len(_rows(session, "xa")) >= n)
        startup["pane open, cells drawn (s)"] = (
            round(time.monotonic() - opened_at, 2) if drawn else f">{CAP}"
        )
        await _settle(session)
        startup["pane open frames"] = len(session.frames) - open_frames
        startup["pane open reads"] = METER.reads - open_reads
        desk = {
            "name": "Both",
            "items": [{"id": "k3x9ab", **_link("pa")}, {"id": "q7m2zz", **_link("pb")}],
        }
        session.notify(("desks", "ops", "desk.create"), {"desk_id": "abcd1234", "desk": desk})
        await _until(lambda: all(session.cells(p) and session.pane(p, "set_head") for p in planes))
        await _settle(session)

        one, two = cells[0], cells[1]
        actions = [
            (
                "set_prog (keystroke)",
                nuspace.cell.set_prog(one, PARKS + "# edit\n", fabrics=[], skip_validation=True),
            ),
            ("set_meta", nuspace.cell.set_meta(one, {"k": 1})),
            ("rename cell", nuspace.cell.rename(nuspace.Cell.from_id(two), "renamed")),
            ("move cell", nuspace.cell.move(nuspace.Cell.from_id(two), before=one)),
            ("cell.add to pa", nuspace.cell.add("pa", PARKS, fabrics=[], skip_validation=True)),
            ("remove cell", nuspace.cell.remove(nuspace.Cell.from_id(two))),
            ("restore cell", nuspace.cell.restore(nuspace.Cell.from_id(two))),
            ("rename plane pa", nuspace.cell.rename(nuspace.Cell.from_id("pa"), "PA2")),
            ("cell.add to pb", nuspace.cell.add("pb", "x = 1", fabrics=[], skip_validation=True)),
        ]
        rows = []
        for label, term in actions:
            before_frames = len(session.frames)
            before_passes, before_reads = Passes.count, METER.reads
            before_child = ChildWakes.count
            before_att = _attempts(
                await space.run(nuspace.atomic(Space.execs[run].cells.extract()))
            )
            await space.do(term)
            took, settled = await _settle(session)
            after_att = _attempts(await space.run(nuspace.atomic(Space.execs[run].cells.extract())))
            restarted = sum(1 for k, v in after_att.items() if before_att.get(k) not in (None, v))
            began = sum(1 for k in after_att if k not in before_att)
            shipped = {}
            for f in session.frames[before_frames:]:
                p = f.payload if isinstance(f.payload, dict) else {}
                op = p.get("op")
                if not op:
                    continue
                where = tuple(f.ref)[-1] if tuple(f.ref)[:2] == ("viewer", "panes") else ""
                shipped[f"{where}:{op}" if where else op] = (
                    shipped.get(f"{where}:{op}" if where else op, 0) + 1
                )
            rows.append(
                {
                    "action": label,
                    "frames": shipped,
                    "passes": Passes.count - before_passes,
                    "child": ChildWakes.count - before_child,
                    "restarted": restarted,
                    "began": began,
                    "reads": METER.reads - before_reads,
                    "settle_s": round(took, 2) if settled else f">{CAP}",
                }
            )
        for task in (tab, body):
            task.cancel()
        await asyncio.gather(tab, body, return_exceptions=True)
        return rows, startup


def _made():
    from _support.made import MADE

    return MADE


def _rows(session, pane: str) -> set:
    """The cells whose row the pane shipped (``set_cell``), by id."""
    return {w["cell"]["id"] for w in session.pane(pane, "set_cell")}


def _shipped(session, since: int) -> dict:
    out = {}
    for f in session.frames[since:]:
        p = f.payload if isinstance(f.payload, dict) else {}
        op = p.get("op")
        if not op:
            continue
        where = tuple(f.ref)[-1] if tuple(f.ref)[:2] == ("viewer", "panes") else ""
        k = f"{where}:{op}" if where else op
        out[k] = out.get(k, 0) + 1
    return out


#: Cells a tail plane drives: its prog's page.
PAGE = 20


async def bench_tail(n: int) -> tuple[list, dict]:
    from _support import tail
    from _support.roles import install_roles
    from _support.session import FakeSession

    from nuspace.kernel.body import cell_body
    from nuspace.web.ops.specs import scan
    from nuspace.web.server.device import connection
    from nuspace.web.server.driver import ensure_favorites
    from nuspace.web.shapes import Conn
    from nustd.ui.core.session import Session

    async with Space_() as space:
        await space.run(install_roles())
        await space.run(ensure_favorites())
        await space.do(_plane(ROOT, "pt", "PT", prog=tail.SOURCE, classes=["web"]))
        await space.do(nuspace.cell.set_meta("pt", {"page": PAGE}))
        await space.run(_cells("pt", n))
        cells = await space.run(nuspace.atomic(nuspace.plane.children("pt")))

        await space.run(nuspace.atomic(nuspace.run.add(nuspace.Cell.from_id("pt"), into=_made())))
        run = await space.run(_made())
        await space.do(nuspace.run.start(run, carrier={}))
        body = asyncio.create_task(nu.arun(cell_body(["root", "pt"], run=run), space.ctx))
        began = Space.execs[run].cells
        ok = await _wait_live(space, began, PAGE)
        startup = {"window began": ok}

        session = FakeSession()
        ctx = space.ctx.bind(Session, session)
        tab = asyncio.create_task(nu.arun(scan(["testing"]) >> connection(nu.Str("s1")), ctx))
        await _until(lambda: session.writes("set_branch"))
        await _settle(session)
        open_frames, open_reads = len(session.frames), METER.reads
        opened_at = time.monotonic()
        session.notify(
            ("viewer", "ops", "planes.open"),
            {"pane_ids": ["xt"], "planes": {"xt": "pt"}, "params": {}},
        )
        await _until(lambda: session.pane("xt", "set_order"))
        await space.do(Conn.connections["s1"].panes["xt"].run.set(run))
        await _until(lambda: len(_rows(session, "xt")) >= PAGE)
        took, settled = await _settle(session)
        startup["open (s)"] = round(time.monotonic() - opened_at, 2) if settled else f">{CAP}"
        startup["open frames"] = len(session.frames) - open_frames
        startup["open reads"] = METER.reads - open_reads
        startup["rows shipped"] = len(_rows(session, "xt"))
        startup["cell arms"] = len(
            {w["status"]["cell_id"] for w in session.pane("xt", "set_cell_status")}
        )

        newest, oldest = cells[-1], cells[0]
        actions = [
            (
                "keystroke, driven cell",
                nuspace.cell.set_prog(newest, "x = 2", fabrics=[], skip_validation=True),
            ),
            (
                "write, undriven cell",
                nuspace.cell.set_prog(oldest, "x = 2", fabrics=[], skip_validation=True),
            ),
            (
                "cell.add (window moves)",
                nuspace.cell.add("pt", "x = 1", fabrics=[], skip_validation=True),
            ),
        ]
        rows = []
        for label, term in actions:
            since, before_reads = len(session.frames), METER.reads
            await space.do(term)
            took, settled = await _settle(session)
            rows.append(
                {
                    "action": label,
                    "frames": _shipped(session, since),
                    "reads": METER.reads - before_reads,
                    "settle_s": round(took, 2) if settled else f">{CAP}",
                }
            )
        for task in (tab, body):
            task.cancel()
        await asyncio.gather(tab, body, return_exceptions=True)
        return rows, startup


async def _wait_live(space, live, n) -> bool:
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        got = await space.run(nuspace.atomic(nu.Len(nu.list(live.keys()))))
        if got >= n:
            return True
        await asyncio.sleep(0.2)
    return False


# --- main ----------------------------------------------------------------------------------


def _print_ops(n, rows):
    print(f"\n## ops, N = {n}\n")
    print("| op | ms | reads |")
    print("| --- | ---: | ---: |")
    for label, ms, reads in rows:
        print(f"| {label} | {ms:.1f} | {reads} |")


def _print_wakes(n, rows, startup):
    print(f"\n## wakes, N = {n}\n")
    print("startup: " + ", ".join(f"{k} {v}" for k, v in startup.items()) + "\n")
    print(
        "| action | frames shipped | supervise passes | child wakes | restarted | began | reads | settle s |"
    )
    print("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for r in rows:
        frames = ", ".join(f"{k} {v}" for k, v in sorted(r["frames"].items())) or "none"
        print(
            f"| {r['action']} | {frames} | {r['passes']} | {r['child']} | {r['restarted']} | {r['began']} | {r['reads']} | {r['settle_s']} |"
        )


def _print_tail(n, rows, startup):
    print(f"\n## tail, N = {n}, driving {PAGE}\n")
    print("open: " + ", ".join(f"{k} {v}" for k, v in startup.items()) + "\n")
    print("| action | frames shipped | reads | settle s |")
    print("| --- | --- | ---: | ---: |")
    for r in rows:
        frames = ", ".join(f"{k} {v}" for k, v in sorted(r["frames"].items())) or "none"
        print(f"| {r['action']} | {frames} | {r['reads']} | {r['settle_s']} |")


async def main(sizes, part):
    METER.install()
    for n in sizes:
        if part in ("tail", "all"):
            rows, startup = await bench_tail(n)
            _print_tail(n, rows, startup)
        if part in ("ops", "all"):
            _print_ops(n, await bench_ops(n))
        if part in ("wakes", "all"):
            rows, startup = await bench_wakes(n)
            _print_wakes(n, rows, startup)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sizes", default="100,1000")
    parser.add_argument("--part", choices=("ops", "wakes", "tail", "all"), default="all")
    parser.add_argument("--redis", action="store_true", help="notify through a private valkey")
    args = parser.parse_args()
    REDIS.on = args.redis
    asyncio.run(main([int(s) for s in args.sizes.split(",")], args.part))
