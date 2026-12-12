"""Running a space: the registry, where a space lives, the blocks, and local's entry points for real.

The registry is plain python. The layout, the lock, the notifier, the
requirement and the resources are file system work, tested on their own.
``local.init``, ``infra``, ``kernel``, ``web`` and ``open`` run for real
on sqlite with the space's notifier, with real workers, held open while
the test reads. ``local.run`` runs in a process of its own, holding infra,
with its two children: killed web comes back, a killed kernel ends it
while infra still answers. ``nuspace run`` stops on SIGINT, as Ctrl+C
does, or on SIGTERM, as ``kill`` does, and ``nuspace run --headless`` is
killed with SIGKILL, as a crash is.
"""

from __future__ import annotations

import asyncio
import contextlib
import functools
import importlib
import json
import logging
import os
import pty
import select
import signal
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import warnings
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from _support import fixed
from _support.kernel import ASYNC, _Hold
from _support.kernel_selectors import Tagged
from _support.made import MADE, MADE_STORE
from _support.specs import cell_install, plane_install
from nuverse.plane import Kept as PlaneKept
from nuverse.plane import state_of

import nu
import nuspace
import nustd.fs
import nustd.kv
import nustd.pool
import nustd.redis.server
from nu.lang import UNSET, Unset
from nuspace._cli._meta import nearest_space
from nuspace.errors import Missing, Refused
from nuspace.kernel import CLOSED, LEFT_OVER, init
from nuspace.kernel.init import plane_named
from nuspace.shapes import (
    EXIT_INTERRUPTED,
    EXIT_LOST,
    EXIT_OK,
    EXIT_REVOKED,
    FORMAT,
    Space,
    stores,
)
from nuspace.shapes import ROOT as ROOT_ID
from nuspace.space import local
from nuspace.space.blocks import meta as meta_ops
from nuspace.space.blocks.logs import Logged
from nuspace.space.blocks.meta import DATA_DIR, META_FILE, Meta, meta_in
from nuspace.space.blocks.notifier import Answers, served
from nuspace.space.blocks.required import required
from nuspace.space.local import binding, disk
from nuspace.space.local.layout import (
    DATA,
    DIRS,
    INFRA_LOCK,
    INFRA_LOG,
    KERNEL_LOCK,
    KERNEL_LOG,
    META,
    REDIS_DIR,
    ROOT,
    WEB_LOCK,
    WEB_LOG,
)
from nuspace.space.local.layout import STORES as PLACES
from nuspace.space.local.plane import plane_of
from nuspace.space.local.session import ADDRESS, ADDRESS_KEY, KEEP_EVERY, address
from nuspace.space.local.watch import REFUSED, ended
from nuspace.specs import (
    GROUP,
    CellSpec,
    Extension,
    PlaneSpec,
    Registry,
    RegistryWarning,
    discover,
    registered_name,
    short_name,
)
from nuspace.specs import registry as registry_module
from nuspace.web import CONN_STORE, WEB_STORE, Conn, Web
from nuspace.web.ops.specs import registry
from nustd.redis import client as redis_client
from nustd.redis.server.resources import ping, socket_path_at


if TYPE_CHECKING:
    from collections.abc import AsyncIterator


def _plane(name: str, label: str = "") -> PlaneSpec:
    return PlaneSpec(name, label or name, install=plane_install(ASYNC))


def _cell(name: str, source: str = "") -> CellSpec:
    return CellSpec(name, name, description=source, install=cell_install(source or name))


class _Point:
    """An entry point: a name, and what loading it gives."""

    def __init__(self, name: str, load) -> None:
        self.name = name
        self._load = load

    def load(self):
        return self._load()


def _points(monkeypatch, points: list[_Point]) -> list[str]:
    asked: list[str] = []

    def entry_points(*, group: str):
        asked.append(group)
        return points

    monkeypatch.setattr(registry_module, "entry_points", entry_points)
    # The installed listing's cache, fresh over the patched points and dropped after.
    fresh = functools.cache(registry_module._installed.__wrapped__)
    monkeypatch.setattr(registry_module, "_installed", fresh)
    return asked


#: What a fake package's module starts with: the spec classes and an install that makes nothing.
_PACKAGE = (
    "import nu\n"
    "from nuspace.specs import CellSpec, Extension, PlaneSpec\n"
    "def I(spec, **placement):\n    return nu.Noop()\n"
)


@pytest.fixture
def site(tmp_path, monkeypatch):
    """A dir on ``sys.path`` fake packages install into; the installed listing's cache fresh over it."""
    monkeypatch.syspath_prepend(str(tmp_path))
    fresh = functools.cache(registry_module._installed.__wrapped__)
    monkeypatch.setattr(registry_module, "_installed", fresh)
    yield tmp_path
    for mod in [m for m in sys.modules if m.startswith("fakeext_")]:
        del sys.modules[mod]


def _installs(site: Path, extensions: dict[str, str]) -> None:
    """Packages installed in ``site``: by entry point name, the ``Extension(...)`` its module holds.

    One dist lists them all, so its entry points keep the order given, the
    order a space takes them in.
    """
    points = []
    for package, ext in extensions.items():
        (site / f"fakeext_{package}.py").write_text(f"{_PACKAGE}EXT = {ext}\n")
        points.append(f"{package} = fakeext_{package}:EXT")
    dist = site / "fakeext-0.1.dist-info"
    dist.mkdir()
    (dist / "METADATA").write_text("Metadata-Version: 2.1\nName: fakeext\nVersion: 0.1\n")
    (dist / "entry_points.txt").write_text(f"[{GROUP}]\n" + "\n".join(points) + "\n")
    importlib.invalidate_caches()


def _listed(packages: list[str] | tuple[str, ...] | None = None) -> Registry:
    """What a space taking ``packages`` registers: the web device's live listing, scanned."""
    return nu.run(registry(packages))[0]


# --- The registry ----------------------------------------------------------------


def test_merge_keeps_the_first_per_name_and_warns():
    first = Extension((_plane("a.plain", "Mine"),), (_cell("a.text", "a"),))
    second = Extension(
        (_plane("a.plain", "Theirs"), _plane("b.jobs")),
        (_cell("a.text", "b"), _cell("b.heading")),
    )
    with pytest.warns(RegistryWarning) as caught:
        reg = Registry.merge({"a": first, "b": second})
    assert len(caught) == 2
    assert "'a.plain' from b ignored: a registered it first" in str(caught[0].message)
    assert "'a.text' from b ignored: a registered it first" in str(caught[1].message)
    assert list(reg.planes) == ["a.plain", "b.jobs"]
    assert reg.planes["a.plain"].label == "Mine"
    assert reg.cells["a.text"].description == "a"
    assert list(reg.cells) == ["a.text", "b.heading"]


def test_discover_loads_extensions_and_factories_and_skips_the_broken(monkeypatch):
    def broken():
        raise ImportError("no such module")

    ext = Extension(planes=(_plane("plain"),))
    asked = _points(
        monkeypatch,
        [
            _Point("plain", lambda: ext),
            _Point("factory", lambda: lambda: Extension(cells=(_cell("text"),))),
            _Point("broken", broken),
            _Point("wrong", lambda: lambda: 42),
            _Point("plain", lambda: Extension(planes=(_plane("again"),))),
        ],
    )
    with pytest.warns(RegistryWarning) as caught:
        found = discover()
    assert asked == [GROUP]
    assert list(found) == ["plain", "factory"]
    assert [p.name for p in found["plain"].planes] == ["plain.plain"]
    assert [s.name for s in found["factory"].cells] == ["factory.text"]
    said = [str(w.message) for w in caught]
    assert any("'broken' failed to load" in s for s in said)
    assert any("'wrong' is not an Extension: int" in s for s in said)
    assert any("'plain' is installed twice" in s for s in said)


def test_installed_planes_are_named_after_their_package(site):
    """Two packages may add a plane or a Cell of one short name."""
    _installs(
        site,
        {
            "tools": 'Extension((PlaneSpec("chat", "Tools", install=I),), (CellSpec("text", "text", install=I),))',
            "agents": 'Extension((PlaneSpec("chat", "Agents", install=I),), (CellSpec("text", "text", install=I),))',
        },
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error", RegistryWarning)
        reg = _listed(["tools", "agents"])
    assert {n: p.label for n, p in reg.planes.items()} == {
        "tools.chat": "Tools",
        "agents.chat": "Agents",
    }
    assert list(reg.cells) == ["tools.text", "agents.text"]


def test_a_package_spec_knows_the_name_it_registers_under(site):
    """What code holding the package's own spec writes as made_by."""
    ext = 'Extension((PlaneSpec("chat", "chat", install=I),), (CellSpec("slider", "slider", install=I),))'
    _installs(site, {"tools": ext})
    own = importlib.import_module("fakeext_tools").EXT
    plane, cell = own.planes[0], own.cells[0]
    assert registered_name(plane) == "tools.chat"
    assert registered_name(cell) == "tools.slider"
    assert registered_name(_cell("slider")) == "slider"
    reg = _listed(["tools"])
    assert registered_name(reg.cells["tools.slider"]) == "tools.slider"
    assert short_name("tools.slider") == short_name("slider") == "slider"


def test_a_space_takes_the_packages_it_names(site):
    _installs(
        site,
        {
            "tools": 'Extension((PlaneSpec("chat", "chat", install=I),))',
            "agents": 'Extension((PlaneSpec("crew", "crew", install=I),), (CellSpec("text", "text", install=I),))',
        },
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error", RegistryWarning)
        assert list(_listed(["agents"]).planes) == ["agents.crew"]
        # Entry point order, whatever order they are named in.
        assert list(_listed(["agents", "tools"]).planes) == ["tools.chat", "agents.crew"]
        none = _listed(())
    assert (list(none.planes), list(none.cells)) == ([], [])
    # A package named and not installed is refused, as an unknown extension always was.
    with pytest.raises(LookupError, match="'nobody'"):
        _listed(["tools", "nobody"])


def test_the_tests_specs_register_through_their_installed_package():
    reg = _listed(["testing"])
    assert list(reg.planes) == ["testing.plain", "testing.jobs"]
    assert list(reg.cells) == ["testing.text", "testing.program", "testing.tail", "testing.snap"]
    assert list(reg.entities) == ["testing.Note", "testing.Plain"]


# --- Layout ------------------------------------------------------------------------


def data_dir(root: Path) -> Path:
    """The data dir of the space at ``root``, as local lays it out."""
    return Path(root) / DATA_DIR


def _on_root(root: Path, term: nu.Nu, *, create: bool = False) -> object:
    """``term`` run with local's read only mount of ``root`` bound, as the checks before the data dir run."""
    return nu.run(disk.rooted(str(root), term, create=create))[0]


def _on_data(root: Path, term: nu.Nu, *, create: bool = False) -> object:
    """``term`` run with local's mounts of ``root`` and its data dir bound, as an entry point runs."""
    return _on_root(root, disk.mounted(term, create=create), create=create)


def read_meta(root: Path) -> Meta | None:
    """``meta.json`` of the space at ``root``, read through local's mounts as every entry point reads it."""
    if not data_dir(root).is_dir():
        return None
    return _on_data(root, meta_in(META))


def write_meta(root: Path, meta: Meta) -> None:
    """``root`` a space whose ``meta.json`` holds ``meta``, written plain."""
    data_dir(root).mkdir(parents=True, exist_ok=True)
    fields = {"assembly": meta.assembly, "made_at": meta.made_at, "init": meta.init}
    (data_dir(root) / META_FILE).write_text(json.dumps(fields) + "\n")


def is_space(root: Path) -> bool:
    return Path(root).is_dir() and _on_root(root, disk.is_space())


def is_older(root: Path) -> bool:
    return _on_root(root, disk.is_older())


def made_before(root: Path) -> bool:
    return _on_root(root, disk.made_before())


def holder(path: Path) -> dict | None:
    """The record a lock file names its last holder by, None for none. Read by a process holding no lock."""
    said = Path(path).read_text() if Path(path).exists() else ""
    return json.loads(said) if said.strip() else None


def held(root: Path, lock: str) -> bool:
    """Whether some process holds the lock file ``lock`` of the space at ``root`` now."""
    return _on_data(root, disk.held(DATA / lock))


def _mark(root: Path) -> None:
    """``root`` made a space as far as finding one goes: its ``meta.json``."""
    write_meta(root, Meta("local", "2026-11-18T00:00:00+00:00"))


def stamp(root: Path, assembly: str) -> Meta:
    """The meta stamp run on ``root``, as ``init`` runs it: its meta, written when there is none."""
    _on_data(root, meta_ops.stamp(META, ROOT.where(), assembly), create=True)
    return read_meta(root)


def set_init(root: Path, init: bool = True) -> Meta:
    """The init flag set on ``root``'s meta, as ``init`` sets it last."""
    _on_data(root, meta_ops.set_init(META, ROOT.where(), init))
    return read_meta(root)


def _made_before(root: Path) -> None:
    """``root`` made a space as one was before ``meta.json``: its Space store file alone."""
    file = data_dir(root) / PLACES[Space].file
    file.parent.mkdir(parents=True)
    file.touch()


@pytest.mark.parametrize(
    ("given", "root"),
    [
        ("~", "/home/u"),
        ("~/s", "/home/u/s"),
        ("s/t", "/w/s/t"),
        ("/abs", "/abs"),
        (Path("s"), "/w/s"),
    ],
)
def test_a_root_is_made_absolute_with_its_home_expanded_in_the_process_it_runs_in(given, root):
    from nustd.os import FakeProcess

    on = nu.Provide(FakeProcess, kwargs={"cwd": "/w", "env": {"HOME": "/home/u"}})
    assert nu.run(nu.With(on, body=meta_ops.resolve_root(given)))[0] == root


def test_a_space_is_found_by_its_meta_up_from_here(tmp_path):
    root = tmp_path / "space"
    nested = root / "a" / "b"
    nested.mkdir(parents=True)
    assert not is_space(root)
    assert nearest_space(nested) is None
    # A data dir alone (the user's ~/.nuspace config) is no space.
    (root / DATA_DIR).mkdir()
    assert nearest_space(nested) is None
    _mark(root)
    assert is_space(root)
    assert nearest_space(nested) == root.resolve()


@pytest.mark.parametrize("old", ["CURRENT", "kernel.sqlite", f"{DATA_DIR}/kernel.sqlite"])
def test_an_older_space_is_told_apart(tmp_path, old):
    (tmp_path / old).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / old).touch()
    assert is_older(tmp_path)
    with pytest.raises(Refused, match="older nuspace store format"):
        nu.run(disk.marked(str(tmp_path), nu.Noop()))
    assert not (data_dir(tmp_path) / META_FILE).exists()
    _mark(tmp_path)
    assert not is_older(tmp_path)


def test_the_data_dir_holds_a_folder_per_store(tmp_path):
    _on_data(tmp_path, DATA.mkdir(*DIRS), create=True)
    for root in PLACES:
        assert (data_dir(tmp_path) / PLACES[root].file).parent.is_dir()


def test_meta_names_the_assembly_and_another_assembly_is_refused(tmp_path):
    made = stamp(tmp_path, "local")
    assert read_meta(tmp_path) == made
    assert made.assembly == "local"
    assert stamp(tmp_path, "local") == made
    with pytest.raises(Refused, match="space of the 'local' assembly, not 'shard'"):
        stamp(tmp_path, "shard")
    (data_dir(tmp_path) / META_FILE).write_text("{oops")
    with pytest.raises(Refused, match="does not read as a space's meta"):
        read_meta(tmp_path)


def test_the_init_flag_is_a_plain_bool_false_when_missing(tmp_path):
    made = stamp(tmp_path, "local")
    assert made.init is False
    raw = '{"assembly": "local", "made_at": "2026-11-18T00:00:00+00:00"}'
    (data_dir(tmp_path) / META_FILE).write_text(raw)
    assert read_meta(tmp_path).init is False
    assert set_init(tmp_path).init is True
    assert '"init": true' in (data_dir(tmp_path) / META_FILE).read_text()
    assert read_meta(tmp_path) == Meta("local", "2026-11-18T00:00:00+00:00", init=True)


def test_a_space_made_before_meta_is_found_and_adopted_and_its_host_lock_ignored(tmp_path):
    root = tmp_path / "space"
    _made_before(root)
    (data_dir(root) / "host.lock").write_text(f"{socket.gethostname()} 1 0\n")
    assert made_before(root)
    assert not is_space(root)
    assert not is_older(root)
    nu.run(disk.marked(str(root), nu.Noop()))
    assert read_meta(root).assembly == "local"
    assert is_space(root)
    assert not made_before(root)


# --- The lock ----------------------------------------------------------------------


@contextlib.asynccontextmanager
async def _locked(root: Path, lock: str, what: str) -> AsyncIterator[None]:
    """The lock file ``lock`` of the space at ``root`` held by this process, on this loop, while inside."""
    loop = asyncio.get_running_loop()
    ready, done = loop.create_future(), asyncio.Event()
    body = nu.let(lambda _: nu.Noop(), _=_Hold(ready, done))
    term = disk.rooted(str(root), disk.mounted(nustd.fs.Lock(DATA / lock, what, body=body)))
    task = asyncio.create_task(nu.arun(term))
    waiting = asyncio.ensure_future(asyncio.shield(ready))
    finished, _ = await asyncio.wait({waiting, task}, timeout=30, return_when="FIRST_COMPLETED")
    if task in finished:
        task.result()
    try:
        yield
    finally:
        done.set()
        await asyncio.wait_for(task, 15)


def _take(root: Path, lock: str, what: str, body: nu.Nu | None = None) -> None:
    """The lock file ``lock`` of ``root`` taken as an entry point takes one, refused as local refuses."""
    taken = nustd.fs.Lock(DATA / lock, what, body=nu.Noop() if body is None else body)
    _on_data(root, disk.told(taken))


def test_the_lock_names_its_holder_and_refuses_a_second_take(tmp_path):
    data_dir(tmp_path).mkdir()
    told = f"the kernel of this space runs on {socket.gethostname()}, pid {os.getpid()}. Stop it"
    second = nustd.fs.Lock(DATA / KERNEL_LOCK, "kernel", body=nu.Noop())
    with pytest.raises(Refused, match=told):
        _take(tmp_path, KERNEL_LOCK, "kernel", second)
    record = holder(data_dir(tmp_path) / KERNEL_LOCK)
    assert (record["host"], record["pid"], record["what"]) == (
        socket.gethostname(),
        os.getpid(),
        "kernel",
    )
    _take(tmp_path, KERNEL_LOCK, "kernel")


#: Takes the kernel's lock of the space at argv[1], says so, then sleeps.
_HOLDS = """
import sys
import nu
import nustd.fs
from nuspace.space.local import disk
from nuspace.space.local.layout import DATA, KERNEL_LOCK
said = nu.host(lambda: print("held", flush=True), name="Said")
lock = nustd.fs.Lock(DATA / KERNEL_LOCK, "kernel", body=nu.let(lambda _: nu.Delay(60), _=said()))
nu.run(disk.rooted(sys.argv[1], disk.mounted(lock)))
"""


def test_a_lock_another_process_holds_refuses_the_open(tmp_path):
    data_dir(tmp_path).mkdir()
    other = subprocess.Popen(  # noqa: S603
        [sys.executable, "-c", _HOLDS, str(tmp_path)], stdout=subprocess.PIPE, text=True
    )
    try:
        assert other.stdout.readline().strip() == "held"
        assert held(tmp_path, KERNEL_LOCK)
        told = f"the kernel of this space runs on {socket.gethostname()}, pid {other.pid}. Stop it"
        with pytest.raises(Refused, match=told):
            _take(tmp_path, KERNEL_LOCK, "kernel")
    finally:
        other.kill()
        other.communicate()
    # Its holder died: the lock went with it.
    assert not held(tmp_path, KERNEL_LOCK)
    _take(tmp_path, KERNEL_LOCK, "kernel")


# --- local.init -------------------------------------------------------------------------


_EVERY_STORE = (*stores.CORE, WEB_STORE, CONN_STORE)


async def _aread(root: Path, term: nu.Nu, stores=_EVERY_STORE) -> object:
    """``term`` read from the space at ``root``, its stores opened plain, beside any driver."""
    data = data_dir(root)
    navs = [
        nustd.kv.sqlite_navigator(str(data / PLACES[s.root].file), tags=(s.root,)) for s in stores
    ]
    value, _ = await nu.arun(nu.With(*navs, body=nuspace.atomic(term)))
    return value


def _read(root: Path, term: nu.Nu, stores=_EVERY_STORE) -> object:
    """``term`` read from the space at ``root``, its stores opened plain."""
    return asyncio.run(_aread(root, term, stores))


async def _apoll(root: Path, term: nu.Nu, pred, stores=_EVERY_STORE, timeout: float = 30.0):
    """``term`` read from ``root`` until ``pred`` holds of it, while a driver runs the space."""
    deadline = time.monotonic() + timeout
    while True:
        with contextlib.suppress(Exception):  # the kernel may not have made the stores yet
            value = await _aread(root, term, stores)
            if pred(value):
                return value
        if time.monotonic() > deadline:
            msg = f"timed out polling {root}"
            raise AssertionError(msg)
        await asyncio.sleep(0.2)


async def _awrite(root: Path, store, term: nu.Nu) -> None:
    """``term`` written to the space at ``root``, ``store`` opened plain: one store, or a tuple of them."""
    held = store if isinstance(store, tuple) else (store,)
    navs = [
        nustd.kv.sqlite_navigator(str(data_dir(root) / PLACES[s.root].file), tags=(s.root,))
        for s in held
    ]
    await nu.arun(nu.With(*navs, body=nuspace.atomic(term)))


def _write(root: Path, store, term: nu.Nu) -> None:
    asyncio.run(_awrite(root, store, term))


def _booted() -> nu.Nu:
    """The planes an open runs: ``[/.init, its boot list, its held list]``. One read."""
    return nu.List.of(
        plane_named(init.NAME), nu.list(init.boot_list().keys()), nu.list(init.held_list().keys())
    )


def _runs_up() -> nu.Nu:
    """``[the planes an open runs, the live runs, every run's row, opened_at]``. One read."""
    return nu.List.of(
        _booted(),
        nu.list(Space.run_indexes.live.keys()),
        Space.runs.extract(),
        Space.info.opened_at.fallback(0.0),
    )


#: How long the live runs stay the same before the open counts as settled, in seconds.
SETTLED = 2.0


def _up(read) -> bool:
    """Whether every plane an open runs is up: what :func:`_runs_up` read.

    Up is one live run, started, or a run of this open that ended ``ok``:
    an installed autoseed plane may run to completion at each open (eg
    nuverse's home indexer and desk pruner), the others stay live.
    """
    (first, boot, held), live, rows, opened = read
    want = {first, *boot, *held}
    planes = [rows[r]["cell"][-1] for r in live]
    done = {
        row["cell"][-1]
        for row in rows.values()
        if row.get("exit") == EXIT_OK and row.get("created_at", 0.0) >= opened
    }
    once = len(planes) == len(set(planes)) and set(planes) <= want
    started = all(rows[r].get("started_at") for r in live)
    return once and started and want <= set(planes) | done


def _all_up():
    """A check of :func:`_runs_up`'s reads: every plane up, and the live runs the same for :data:`SETTLED` seconds.

    Settled, so a plane that runs to completion has ended before a test
    reads which runs are live: those are the ones a close or a kill meets.
    """
    seen: dict = {}

    def check(read) -> bool:
        if not _up(read):
            seen.clear()
            return False
        live, now = tuple(sorted(read[1])), time.monotonic()
        if seen.get("live") != live:
            seen.update(live=live, at=now)
            return False
        return now - seen["at"] >= SETTLED

    return check


def _make(root: Path) -> None:
    nu.eval_in_loop(nu.compile(local.init(root)), nu.Context())


def test_init_seeds_a_fresh_space_and_keeps_an_existing_one(tmp_path):
    root = tmp_path / "space"
    _make(root)
    assert is_space(root)
    info = _read(root, Space.info.extract())
    assert info["format"] == FORMAT
    assert info["throwaway"] is False
    nodes = set(_read(root, nu.list(Space.nodes.keys())))
    first = _read(root, plane_named(init.NAME))
    assert {ROOT_ID, first} <= nodes
    # Web's own init: Favorites, once. Its planes come from installed autoseed specs.
    assert _read(root, Web.desks_seeded) is True
    # Installed autoseed specs may boot their planes through /.init.
    booted = set(_read(root, nu.list(init.boot_list().keys())))
    assert booted <= nodes
    # A second make keeps what is there: a booted plane stays booted.
    booting = nuspace.Cell.from_id(first).state(init.Boot).planes
    _write(root, (stores.SPACE_STORE, stores.STATE_STORE), booting.set_item("mine", True))
    _make(root)
    assert "mine" in _read(root, nu.list(init.boot_list().keys()))
    assert _read(root, Space.info.created_at) == info["created_at"]


def test_init_records_a_throwaway_space_once(tmp_path):
    """``throwaway`` is written at create: a second init does not change it."""
    root = tmp_path / "space"
    nu.eval_in_loop(nu.compile(local.init(root, throwaway=True)), nu.Context())
    assert _read(root, Space.info.throwaway) is True
    _make(root)
    assert _read(root, Space.info.throwaway) is True


def test_a_space_made_before_throwaway_reads_it_false(tmp_path):
    root = tmp_path / "space"
    _make(root)
    _write(root, stores.SPACE_STORE, Space.info.throwaway.erase())
    assert _read(root, Space.info.throwaway.fallback(False)) is False


def _dump(root: Path) -> dict[str, list]:
    """Every store of the space at ``root``, row by row, as sqlite holds it."""
    rows = {}
    for shape, placed in PLACES.items():
        with contextlib.closing(sqlite3.connect(data_dir(root) / placed.file)) as db:
            rows[shape.__name__] = db.execute("select k, v from kv order by k").fetchall()
    return rows


def test_init_writes_the_flag_last_and_a_second_init_changes_nothing(tmp_path):
    root = tmp_path / "space"
    _make(root)
    meta = read_meta(root)
    assert meta.init is True
    before = _dump(root)
    assert all(before.values())
    _make(root)
    assert _dump(root) == before
    assert read_meta(root) == meta


def test_a_failed_init_leaves_the_flag_unset(tmp_path):
    root = tmp_path / "space"
    _make(root)
    _write(root, stores.SPACE_STORE, Space.info.format.set(FORMAT + 1))
    set_init(root, False)
    with pytest.raises(Refused, match="another store format"):
        _make(root)
    assert read_meta(root).init is False


def test_a_space_made_before_meta_opens_with_its_data_and_gets_its_meta(tmp_path):
    root = tmp_path / "space"
    _make(root)
    created = _read(root, Space.info.created_at)
    (data_dir(root) / META_FILE).unlink()
    (data_dir(root) / "host.lock").write_text("elsewhere 1 0\n")
    assert made_before(root)
    _make(root)
    assert read_meta(root).assembly == "local"
    assert _read(root, Space.info.created_at) == created


def test_init_makes_every_store_and_leaves_conn_and_web_as_they_are(tmp_path):
    root = tmp_path / "space"
    _make(root)
    assert (data_dir(root) / PLACES[Web].file).exists()
    assert (data_dir(root) / PLACES[Conn].file).exists()
    _write(root, CONN_STORE, Conn.connections["tab"].order.set(["p"]))
    home = _read(root, Web.roles["home"])
    _write(root, WEB_STORE, nuspace.web.Web.recents.set([[ROOT_ID, home]]))
    _make(root)
    # Conn is web's driver's to clear, when web starts: init runs no driver.
    assert _read(root, Conn.connections["tab"].order.extract()) == ["p"]
    assert _read(root, nuspace.web.Web.recents.extract()) == [[ROOT_ID, home]]
    assert _read(root, Web.roles["home"]) == home


def test_a_space_of_another_format_is_refused_before_anything_is_written(tmp_path):
    root = tmp_path / "space"
    _make(root)
    _write(root, stores.SPACE_STORE, Space.info.format.set(FORMAT + 1))
    _write(root, CONN_STORE, Conn.connections["tab"].order.set(["p"]))
    with pytest.raises(Refused, match="another store format"):
        _make(root)
    # conn.db is recreated after the format check: the refused open left it.
    assert _read(root, Conn.connections["tab"].order.extract()) == ["p"]
    # The lock went with the refused open.
    assert holder(str(data_dir(root) / KERNEL_LOCK))
    _write(root, stores.SPACE_STORE, Space.info.format.set(FORMAT))
    _make(root)


# --- local.kernel and local.web, for real ------------------------------------------------


async def _held(entry, root: Path, **kwargs):
    """``entry`` (``local.kernel``, ``local.web``) on this loop, held open: ``(ctx, done, task)``.

    Close with ``done.set()``.
    """
    loop = asyncio.get_running_loop()
    ready, done = loop.create_future(), asyncio.Event()
    hold = nu.With(MADE_STORE, body=nu.let(lambda _: nu.Noop(), _=_Hold(ready, done)))
    task = asyncio.create_task(nu.arun(entry(root, body=hold, **kwargs)))
    waiting = asyncio.ensure_future(asyncio.shield(ready))
    finished, _ = await asyncio.wait({waiting, task}, timeout=30, return_when="FIRST_COMPLETED")
    if task in finished:
        task.result()
    return await waiting, done, task


def _initialized(root: Path) -> bool:
    meta = read_meta(root)
    return meta is not None and meta.init


def _on_infra(root: Path, *, body: nu.Nu | Unset = UNSET, **kwargs) -> nu.Nu:
    """``local.kernel`` on ``root`` inside ``local.infra``, both in this process."""
    return local.infra(root, body=local.kernel(root, body=body, **kwargs))


async def _opened(root: Path):
    """``local.kernel`` on its infra held open, no spares, no extensions: ``(ctx, done, task)``.

    A space not initialized yet is initialized first. Closing stops both.
    """
    if not _initialized(root):
        await nu.arun(local.init(root))
    return await _held(_on_infra, root, spares=0, name="nuspace-test")


async def _infra(root: Path):
    """``local.infra`` alone held open: ``(ctx, done, task)``. Initialized first when it is not."""
    if not _initialized(root):
        await nu.arun(local.init(root))
    return await _held(local.infra, root)


async def _kernel(root: Path):
    """``local.kernel`` alone held open, on an infra run beside it: ``(ctx, done, task)``."""
    return await _held(local.kernel, root, spares=0, name="nuspace-test")


async def _served(root: Path):
    """``local.web`` held open on a free port, no tab, no bundle: ``(ctx, done, task)``."""
    return await _held(
        local.web, root, port=_free_port(), open_browser=False, static=None, extensions=()
    )


async def _close(done: asyncio.Event, task: asyncio.Task) -> None:
    done.set()
    await asyncio.wait_for(task, 15)


async def _until(ctx, term, pred, timeout: float = 20.0):
    deadline = time.monotonic() + timeout
    while True:
        value, _ = await nu.arun(nuspace.atomic(term), ctx)
        if pred(value):
            return value
        if time.monotonic() > deadline:
            msg = f"timed out, last read: {value!r}"
            raise AssertionError(msg)
        await asyncio.sleep(0.1)


async def _ended(ctx, runs: list[str]) -> tuple[dict, dict]:
    """The rows of ``runs`` and their exec sheets (``cells``, ``live``, ...), read in ``ctx``."""
    rows, _ = await nu.arun(nuspace.atomic(Space.runs.extract()), ctx)
    sheets, _ = await nu.arun(nuspace.atomic(Space.execs.extract()), ctx)
    return {r: rows[r] for r in runs}, {r: sheets[r] for r in runs}


async def test_a_clean_close_ends_what_is_live_so_the_reopen_reaps_nothing(tmp_path, capfd):
    root = tmp_path / "space"
    before = time.time()
    ctx, done, task = await _opened(root)
    try:
        info, _ = await nu.arun(nuspace.atomic(Space.info.extract()), ctx)
        assert info["path"] == str(root.resolve())
        assert info["opened_at"] >= before
        # One run per plane the open runs, each started: close ends only what was started,
        # an ask still pending is the next kernel's to start.
        (first, boot, held), runs, rows, _ = await _until(ctx, _runs_up(), _all_up())
        planes = {rows[r]["cell"][-1] for r in runs}
        assert planes <= {first, *boot, *held}
        assert first in planes
        assert len(planes) >= 2
        with pytest.raises(
            Refused,
            match=f"the kernel of this space runs on {socket.gethostname()}, pid {os.getpid()}",
        ):
            await nu.arun(local.kernel(root))
    finally:
        done.set()
        await asyncio.wait_for(task, 15)
    capfd.readouterr()
    # The close ended every started run and its execs interrupted; reap finds none.
    ctx, done, task = await _opened(root)
    try:
        assert "nuspace reap" not in capfd.readouterr().err
        ended, sheets = await _ended(ctx, runs)
        assert {(r["exit"], r["error"]) for r in ended.values()} == {(EXIT_INTERRUPTED, CLOSED)}
        execs = [c for sheet in sheets.values() for c in sheet["cells"].values()]
        assert execs
        assert {(c["exit"], c["error"]) for c in execs} == {(EXIT_INTERRUPTED, CLOSED)}
        # Every run's every exec ended by the close: none left live in any run.
        assert all(sheet["live"] == {} for sheet in sheets.values()), sheets
        _, fresh, _, _ = await _until(ctx, _runs_up(), _all_up())
        assert set(fresh).isdisjoint(runs)
    finally:
        done.set()
        await asyncio.wait_for(task, 15)


def test_every_entry_point_compiles_and_validates(tmp_path):
    web = local.web(tmp_path, extensions=["testing"], open_browser=False, static=None, port=0)
    selectors = {".tag": Tagged()}
    for term in (
        local.infra(tmp_path),
        local.kernel(tmp_path, selectors=selectors),
        web,
        local.open(tmp_path, body=nu.Noop()),
        local.init(tmp_path),
        local.run(tmp_path, extensions=["testing"], selectors=selectors, static=None, port=0),
    ):
        nu.validate(nu.compile(term))
    # Building touches nothing.
    assert not data_dir(tmp_path).exists()


#: A process holding a store's file open, as a worker does, until its stdin closes.
_HOLDER = """
import sqlite3, sys
db = sqlite3.connect(sys.argv[1])
db.execute("select count(*) from sqlite_master").fetchall()
print("held", flush=True)
sys.stdin.read()
"""


async def test_web_clears_conn_by_a_commit_while_a_worker_holds_its_file(tmp_path):
    """W2 and W7: at web's start Conn is emptied in place, and the runs nav asked for are stopped."""
    root = tmp_path / "space"
    await nu.arun(local.init(root))
    conn = data_dir(root) / PLACES[Conn].file
    await _awrite(root, CONN_STORE, Conn.connections["old-tab"].order.set(["p"]))

    def asked(run: nu.ObjectRef) -> nu.Nu:
        made = fixed.plane(ROOT_ID, ASYNC, id="p1")
        return made >> nuspace.run.add(nuspace.Cell.from_id("p1"), by="nav", into=run)

    await _awrite(root, stores.SPACE_STORE, nu.let(asked, run=""))
    holder = subprocess.Popen(  # noqa: S603
        [sys.executable, "-c", _HOLDER, str(conn)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        assert holder.stdout.readline().strip() == "held"
        inode = conn.stat().st_ino
        loop = asyncio.get_running_loop()
        ready, done = loop.create_future(), asyncio.Event()
        hold = nu.With(MADE_STORE, body=nu.let(lambda _: nu.Noop(), _=_Hold(ready, done)))
        web = local.web(
            root, port=_free_port(), open_browser=False, static=None, extensions=(), body=hold
        )
        # Web runs only beside a kernel, the kernel on infra: all here, meeting through the files.
        term = local.infra(root, body=nu.Race(local.kernel(root, spares=0), web))
        task = asyncio.create_task(nu.arun(term))
        try:
            waiting = asyncio.ensure_future(asyncio.shield(ready))
            finished, _ = await asyncio.wait(
                {waiting, task}, timeout=30, return_when="FIRST_COMPLETED"
            )
            if task in finished:
                task.result()
            ctx = await waiting
            await _until(ctx, Conn.connections.extract(), lambda tabs: tabs == {})
            # Stopped: interrupted once started, or revoked when the kernel had not started it yet.
            rows = await _until(
                ctx,
                Space.runs.extract(),
                lambda rs: all(
                    r.get("interrupt_at") or r.get("exit") == EXIT_REVOKED
                    for r in rs.values()
                    if r.get("by") == "nav"
                ),
            )
            assert [r for r in rows.values() if r.get("by") == "nav"]
        finally:
            done.set()
            await asyncio.wait_for(task, 15)
        # The same file, never deleted under the process holding it.
        assert conn.stat().st_ino == inode
        assert holder.poll() is None
    finally:
        holder.communicate("")


# --- plane= --------------------------------------------------------------------------------


_COUNTER = PlaneSpec("nudemos.counter", "Counter", install=plane_install(ASYNC, (("count", "1"),)))


async def test_the_plane_opened_on_is_the_newest_of_its_spec_or_a_new_one(store):
    await store.run(plane_of(_COUNTER, MADE))
    first = await store.run(MADE)
    assert first != ""
    await store.run(plane_of(_COUNTER, MADE))
    assert await store.run(MADE) == first
    await store.run(nuspace.atomic(nuspace.cell.remove(nuspace.Cell.from_id(first))))
    await store.run(plane_of(_COUNTER, MADE))
    second = await store.run(MADE)
    assert second not in ("", first)
    ids = Space.indexes.by_spec[registered_name(_COUNTER)].ids
    assert await store.read(nu.list(ids.keys())) == [first, second]


async def test_a_plane_made_through_open_lands_its_kept_props(tmp_path):
    """No web runs: making a spec's plane writes its width into its own State."""
    root = tmp_path / "space"
    await nu.arun(local.init(root))
    spec = PlaneSpec("nudemos.board", "Board", install=plane_install(ASYNC, (("count", "1"),)))
    await nu.arun(local.open(root, body=nu.let(lambda p: plane_of(spec, p), p="")))
    made = Space.indexes.by_spec[registered_name(spec)].ids
    planes = await _aread(root, nu.list(made.keys()))
    assert len(planes) == 1
    assert await _aread(root, state_of(PlaneKept, planes[0]).width) == "doc"


@pytest.mark.parametrize("open_browser", [True, False])
def test_opening_on_a_plane_compiles(monkeypatch, open_browser, tmp_path):
    _points(monkeypatch, [])
    web = local.web(tmp_path, plane=_COUNTER, open_browser=open_browser, static=None)
    run = local.run(plane=_COUNTER, open_browser=open_browser, static=None)
    for term in (web, run):
        nu.validate(nu.compile(term))


async def test_a_plane_by_name_is_installed_when_it_runs_and_found_after(store):
    """A registered name, a value: the install found and built only when the term runs."""
    term = plane_of(nu.Str("testing.") + "jobs", MADE)
    await store.run(term)
    first = await store.run(MADE)
    assert first
    await store.run(term)
    assert await store.run(MADE) == first
    ids = Space.indexes.by_spec["testing.jobs"].ids
    assert await store.read(nu.list(ids.keys())) == [first]


async def test_a_plane_by_an_unknown_name_is_missing_when_it_runs(store, tmp_path):
    # Built, nothing looked up: the name is read when the term runs.
    local.web(tmp_path, plane="nobody.nothing")
    local.run(plane="nobody.nothing")
    term = plane_of("nobody.nothing", MADE)
    with pytest.raises(Missing):
        await store.run(term)


def test_run_refuses_an_option_no_entry_point_takes_or_one_that_does_not_pickle():
    with pytest.raises(TypeError, match="no entry point takes: nobody"):
        local.run(nobody=1)
    with pytest.raises(TypeError, match="must pickle"):
        local.run(selectors={".db": threading.Lock()})


# --- Logs ------------------------------------------------------------------------------


def test_the_log_block_points_logging_at_its_file_while_it_holds(tmp_path):
    path = tmp_path / "kernel" / "kernel.log"

    def said() -> None:
        logging.getLogger("nuspace.test").info("from nuspace")
        logging.getLogger("somelib").info("not this")
        logging.getLogger("somelib").warning("but this")

    nu.run(Logged(str(path), "kernel", body=nu.host(said, name="Said")()))
    logging.getLogger("nuspace.test").warning("after")
    said = path.read_text()
    assert f"kernel up on {socket.gethostname()}, pid {os.getpid()}" in said
    assert "from nuspace" in said
    assert "but this" in said
    assert "not this" not in said
    assert "kernel down" in said
    assert "after" not in said


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


# --- local.open ---------------------------------------------------------------------


class Kept(nu.Shape):
    """What a test's ``open`` body keeps, in a dict the test binds and reads after."""

    value = nu.ObjectRef.slot()


def _open(root: Path, body: nu.Nu) -> None:
    asyncio.run(nu.arun(local.open(root, body=body)))


def _free(root: Path, path: str, what: str) -> None:
    """The lock at ``path`` in ``root``'s data dir is free: this process takes it and lets it go."""
    _take(root, path, what)


def _asked(root: Path, plane: str) -> str:
    """A plane made and a run of it asked for through ``local.open``, one commit. The run's id."""

    def asked(run: nu.ObjectRef) -> nu.Nu:
        made = fixed.plane(ROOT_ID, ASYNC, id=plane, name="Mine")
        return made >> nuspace.run.add(nuspace.Cell.from_id(plane), into=run)

    _open(root, nuspace.atomic(nu.let(asked, run="")))
    (run,) = _read(root, nu.list(Space.run_indexes.live_by_node[plane].ids.keys()))
    return run


def test_open_refuses_where_there_is_no_space(tmp_path):
    with pytest.raises(Missing, match="no space at"):
        _open(tmp_path / "none", nu.Noop())
    assert not (tmp_path / "none").exists()
    # A space made before meta.json is adopted by init alone, never by open.
    _made_before(tmp_path / "before")
    with pytest.raises(Refused, match="is not initialized: run nuspace init"):
        _open(tmp_path / "before", nu.Noop())
    assert not is_space(tmp_path / "before")


def test_open_with_nothing_up_writes_and_leaves_nothing_up(tmp_path):
    root = tmp_path / "space"
    _make(root)
    _open(root, nuspace.atomic(fixed.plane(ROOT_ID, ASYNC, id="p_mine", name="Mine")))
    assert _read(root, Space.entries[ROOT_ID].children["p_mine"].name) == "Mine"
    redis = data_dir(root) / REDIS_DIR
    # Nobody listens with no kernel up: open started no server, published nothing.
    assert not (redis / "redis.pid").exists()
    assert not _answers(redis)
    # No driver lock was taken: both are free.
    _free(root, KERNEL_LOCK, "kernel")
    _free(root, WEB_LOCK, "web")


async def test_open_beside_a_live_kernel_publishes_to_infra_and_the_kernel_hears_the_write(
    tmp_path,
):
    root = tmp_path / "space"
    ctx, done, task = await _opened(root)
    try:
        redis = data_dir(root) / REDIS_DIR
        pid = (redis / "redis.pid").read_text()
        run = await asyncio.to_thread(_asked, root, "p_mine")
        # The kernel hears the ask through the notifier and starts the run.
        started = Space.runs[run].started_at.exists()
        await _until(ctx, started, bool)
        name, _ = await nu.arun(nuspace.atomic(Space.entries[ROOT_ID].children["p_mine"].name), ctx)
        assert name == "Mine"
        # Infra's server is infra's still: not stopped, not replaced.
        assert (redis / "redis.pid").read_text() == pid
        assert _answers(redis)
    finally:
        await _close(done, task)


async def test_a_run_asked_through_open_with_nothing_up_is_started_by_the_next_kernel(tmp_path):
    root = tmp_path / "space"
    await nu.arun(local.init(root))
    run = await asyncio.to_thread(_asked, root, "p_mine")
    assert await _aread(root, Space.runs[run].started_at.exists()) is False
    ctx, done, task = await _opened(root)
    try:
        await _until(ctx, Space.runs[run].started_at.exists(), bool)
        row, _ = await nu.arun(nuspace.atomic(Space.runs[run].extract()), ctx)
        assert row["cell"] == [ROOT_ID, "p_mine"]
        # Started, not reaped: the kernel's start left the ask alone (K2).
        assert row.get("error") != LEFT_OVER
    finally:
        await _close(done, task)


# --- The init check -------------------------------------------------------------------


async def _not_initialized(root: Path, how: str) -> None:
    """``root`` a space whose init has not run: ``meta.json`` without the flag, or one made before it."""
    if how == "made before":
        _made_before(root)
        return
    await nu.arun(local.init(root))
    meta = data_dir(root) / META_FILE
    if how == "flag false":
        set_init(root, False)
    else:
        meta.write_text('{"assembly": "local", "made_at": "2026-11-18T00:00:00+00:00"}')


@pytest.mark.parametrize("how", ["flag false", "flag missing", "made before"])
async def test_infra_kernel_web_and_open_refuse_a_space_not_initialized(tmp_path, how):
    root = tmp_path / "space"
    await _not_initialized(root, how)
    meta = data_dir(root) / META_FILE
    said = meta.read_text() if meta.exists() else None
    refusal = f"the space at {root} is not initialized: run nuspace init, or local.init"
    terms = {
        "infra": local.infra(root),
        "kernel": local.kernel(root, spares=0),
        "web": local.web(root, port=_free_port(), static=None, extensions=()),
        "open": local.open(root, body=nu.Noop()),
    }
    for what, term in terms.items():
        with pytest.raises(Refused) as refused:
            await nu.arun(term)
        assert str(refused.value) == refusal, what
    # Refused before anything is written: no meta made or changed, no driver's log.
    assert (meta.read_text() if meta.exists() else None) == said
    assert not (data_dir(root) / INFRA_LOG).exists()
    assert not (data_dir(root) / KERNEL_LOG).exists()
    assert not (data_dir(root) / WEB_LOG).exists()
    await nu.arun(local.init(root))
    assert read_meta(root).init is True
    await nu.arun(local.open(root, body=nu.Noop()))


async def test_another_assemblys_space_and_an_older_one_stay_refused(tmp_path):
    other = tmp_path / "other"
    write_meta(other, Meta("shard", "2026-11-18T00:00:00+00:00", init=True))
    older = tmp_path / "older"
    data_dir(older).mkdir(parents=True)
    (data_dir(older) / "kernel.sqlite").touch()
    for root, refusal in ((other, "'shard' assembly"), (older, "older nuspace store format")):
        for term in (
            local.kernel(root, spares=0),
            local.open(root, body=nu.Noop()),
            local.init(root),
        ):
            with pytest.raises(Refused, match=refusal):
                await nu.arun(term)


async def test_open_after_a_kernel_alone_lands_a_desk_op(tmp_path):
    """No web ever ran: open binds web's stores, so a desk edit lands, and a later open reads it."""
    root = tmp_path / "space"
    await nu.arun(local.init(root))
    await nu.arun(_on_infra(root, spares=0, body=nu.Noop()))
    (desk,) = await _aread(root, nu.list(Web.desks.keys()))
    plane = await _aread(root, plane_named(init.NAME))
    assert await _aread(root, Web.desks[desk].entries.extract()) == {}
    await nu.arun(
        local.open(root, body=nuspace.atomic(nuspace.web.ops.desks.add_plane(desk, plane)))
    )
    # open yields nothing: the body keeps what it read in a ref this test holds.
    kept: dict[str, object] = {}
    read = Kept.value.set(nuspace.atomic(Web.desks[desk].entries.extract()))
    await nu.arun(local.open(root, body=read), nu.Context().bind(dict, kept, Kept))
    items = kept["value"]
    assert [i["original"] for i in items.values()] == [{"plane": plane, "params": {}}]


# --- local.infra -----------------------------------------------------------------------


#: ``local.infra`` on argv[1] until killed.
_INFRA = """
import sys
import nu
from nuspace.space import local
nu.eval_in_loop(nu.compile(local.infra(sys.argv[1])), nu.Context())
"""


def _redis_procs(redis: Path) -> list[str]:
    """The processes serving the notifier of the dir ``redis``: its server and its keeper."""
    out = subprocess.run(["ps", "-eo", "pid,stat,args"], capture_output=True, text=True).stdout  # noqa: S607
    marks = (str(redis), str(socket_path_at(redis)))
    rows = (line.split(None, 2) for line in out.splitlines()[1:])
    return [r[2] for r in rows if len(r) == 3 and "Z" not in r[1] and any(m in r[2] for m in marks)]


def test_infra_owns_the_notifier_and_it_dies_with_infra(tmp_path):
    root = tmp_path / "space"
    _make(root)
    redis = data_dir(root) / REDIS_DIR
    env = dict(os.environ, NUSPACE_TELEMETRY="0")
    infra = subprocess.Popen([sys.executable, "-c", _INFRA, str(root)], env=env)  # noqa: S603
    try:
        deadline = time.monotonic() + 30
        while not _answers(redis):
            assert infra.poll() is None, "infra exited"
            assert time.monotonic() < deadline, "infra never served the notifier"
            time.sleep(0.05)
        assert held(root, INFRA_LOCK)
        assert (
            f"infra up on {socket.gethostname()}, pid {infra.pid}"
            in (data_dir(root) / INFRA_LOG).read_text()
        )
        assert _redis_procs(redis)
        os.kill(infra.pid, signal.SIGKILL)
        infra.wait()
        deadline = time.monotonic() + 10
        while (_answers(redis) or _redis_procs(redis)) and time.monotonic() < deadline:
            time.sleep(0.05)
        assert not _answers(redis)
        assert _redis_procs(redis) == []
    finally:
        if infra.poll() is None:
            infra.kill()
            infra.wait()


async def test_init_is_refused_while_infra_runs(tmp_path):
    root = tmp_path / "space"
    await nu.arun(local.init(root))
    _, done, task = await _held(local.infra, root)
    try:
        assert _answers(data_dir(root) / REDIS_DIR)
        with pytest.raises(Refused, match="the infra of this space runs"):
            await nu.arun(local.init(root))
        here = f"the infra of this space runs on {socket.gethostname()}, pid {os.getpid()}"
        with pytest.raises(Refused, match=here):
            await nu.arun(local.infra(root))
    finally:
        await _close(done, task)
    assert not _answers(data_dir(root) / REDIS_DIR)
    await nu.arun(local.init(root))


# --- One of each driver ---------------------------------------------------------------


async def test_a_second_kernel_and_a_second_web_are_refused_and_init_too(tmp_path):
    root = tmp_path / "space"
    _, done, task = await _opened(root)
    try:
        here = f"of this space runs on {socket.gethostname()}, pid {os.getpid()}"
        with pytest.raises(Refused, match=f"the kernel {here}"):
            await nu.arun(local.kernel(root))
        with pytest.raises(Refused, match=here):
            await nu.arun(local.init(root))
        # Web beside the kernel is fine: one lock per driver.
        _, wdone, wtask = await _served(root)
        try:
            with pytest.raises(Refused, match=f"the web {here}"):
                await nu.arun(local.web(root, port=_free_port(), static=None, extensions=()))
        finally:
            await _close(wdone, wtask)
    finally:
        await _close(done, task)
    await nu.arun(local.init(root))


async def _web_address(url: str) -> str:
    """What a tab's cell reads of web's address at ``url`` now: the address, or the error it raises."""
    try:
        return (await nu.arun(redis_client.connect(ADDRESS, url, body=address())))[0]
    except ConnectionError as e:
        return str(e)


async def test_web_keeps_its_address_in_the_spaces_redis_while_it_runs(tmp_path):
    """Set when web starts, read by a tab's cell as a term, deleted when web stops."""
    root = tmp_path / "space"
    ctx, done, task = await _opened(root)
    try:
        url, _ = await nu.arun(binding.redis_url(), ctx)
        assert (await _web_address(url)).startswith("No web runs on this space")
        wctx, wdone, wtask = await _served(root)
        try:
            held, _ = await nu.arun(ADDRESS.get(ADDRESS_KEY), wctx)
            assert held.startswith("127.0.0.1:")
            assert await _web_address(url) == held
        finally:
            await _close(wdone, wtask)
        assert (await _web_address(url)).startswith("No web runs on this space")
    finally:
        await _close(done, task)


async def test_web_deletes_its_address_when_it_fails(tmp_path):
    root = tmp_path / "space"
    ctx, done, task = await _opened(root)
    try:
        url, _ = await nu.arun(binding.redis_url(), ctx)
        seen: list[str] = []
        look = nu.host(
            lambda held: seen.append(held),
            name="LookAddress",
            base=nu.lang.ScalarAction,
            mutates=frozenset({0}),
        )
        boom = look(ADDRESS.get(ADDRESS_KEY)) >> nu.raise_(RuntimeError, "web broke")
        web = local.web(
            root, port=_free_port(), open_browser=False, static=None, extensions=(), body=boom
        )
        with pytest.raises(RuntimeError, match="web broke"):
            await nu.arun(web)
        assert seen and seen[0].startswith("127.0.0.1:")
        assert (await _web_address(url)).startswith("No web runs on this space")
    finally:
        await _close(done, task)


async def test_web_sets_its_address_again_when_the_server_lost_it(tmp_path):
    """A notification server its keeper started again comes back empty: web sets its address again."""
    root = tmp_path / "space"
    ctx, done, task = await _opened(root)
    try:
        url, _ = await nu.arun(binding.redis_url(), ctx)
        wctx, wdone, wtask = await _served(root)
        try:
            held, _ = await nu.arun(ADDRESS.get(ADDRESS_KEY), wctx)
            await nu.arun(ADDRESS.delete(ADDRESS_KEY), wctx)
            deadline = time.monotonic() + 5 * KEEP_EVERY
            while await _web_address(url) != held:
                assert time.monotonic() < deadline, "web never set its address again"
                await asyncio.sleep(0.05)
        finally:
            await _close(wdone, wtask)
        # Gone with web, and not set again after.
        await asyncio.sleep(2 * KEEP_EVERY)
        assert (await _web_address(url)).startswith("No web runs on this space")
    finally:
        await _close(done, task)


async def test_a_killed_notifier_comes_back_and_the_kernel_hears_writes_again(tmp_path):
    """The server SIGKILLed under a live kernel: its keeper starts it again and the stores reconnect.

    The ask lands after the restart; the dispatcher's re-checks are 30 s
    apart, so a start well inside that heard the notification.
    """
    root = tmp_path / "space"
    ctx, done, task = await _opened(root)
    try:
        redis = data_dir(root) / REDIS_DIR
        old = int((redis / "redis.pid").read_text())
        os.kill(old, signal.SIGKILL)
        deadline = time.monotonic() + 10
        while not (_answers(redis) and int((redis / "redis.pid").read_text() or 0) != old):
            assert time.monotonic() < deadline, "the notifier never came back"
            await asyncio.sleep(0.05)
        run = await asyncio.to_thread(_asked, root, "p_mine")
        await _until(ctx, Space.runs[run].started_at.exists(), bool, timeout=10.0)
    finally:
        await _close(done, task)
    assert not _answers(redis)


async def test_infra_stops_saying_so_when_its_notifier_is_gone_for_good(tmp_path, monkeypatch):
    """Server and keeper both killed, so nothing starts it again: infra ends rather than run on deaf."""
    from nuspace.space.blocks import notifier as notifier_block

    monkeypatch.setattr(notifier_block, "WATCH_EVERY", 0.2)
    root = tmp_path / "space"
    await nu.arun(local.init(root))
    redis = data_dir(root) / REDIS_DIR
    task = asyncio.create_task(nu.arun(local.infra(root)))
    try:
        deadline = time.monotonic() + 30
        while not (redis / "redis.pid").exists() or not _answers(redis):
            assert time.monotonic() < deadline, "infra never served"
            await asyncio.sleep(0.05)
        await asyncio.sleep(1.0)  # past the server's start: infra's body runs
        server = int((redis / "redis.pid").read_text())
        ppid = subprocess.run(  # noqa: S603 -- ps on a pid we read
            ["ps", "-o", "ppid=", "-p", str(server)],  # noqa: S607
            capture_output=True,
            text=True,
            check=True,
        )
        os.kill(int(ppid.stdout), signal.SIGKILL)  # the keeper
        os.kill(server, signal.SIGKILL)
        with pytest.raises(notifier_block.NotifierGone, match=r"redis\.log"):
            await asyncio.wait_for(task, 15)
    finally:
        if not task.done():
            task.cancel()
            await asyncio.wait({task})
    assert not held(root, INFRA_LOCK)


async def test_infra_goes_on_while_its_notifier_is_alive_and_not_answering(tmp_path, monkeypatch):
    """The server paused well past the watch's three looks, then resumed: slow is not gone."""
    from nuspace.space.blocks import notifier as notifier_block

    monkeypatch.setattr(notifier_block, "WATCH_EVERY", 0.2)
    root = tmp_path / "space"
    await nu.arun(local.init(root))
    redis = data_dir(root) / REDIS_DIR
    task = asyncio.create_task(nu.arun(local.infra(root)))
    try:
        deadline = time.monotonic() + 30
        while not (redis / "redis.pid").exists() or not _answers(redis):
            assert time.monotonic() < deadline, "infra never served"
            await asyncio.sleep(0.05)
        await asyncio.sleep(1.0)  # past the server's start: infra's body runs
        server = int((redis / "redis.pid").read_text())
        os.kill(server, signal.SIGSTOP)
        try:
            assert not _answers(redis)
            done, _ = await asyncio.wait({task}, timeout=6.0)
        finally:
            with contextlib.suppress(ProcessLookupError):  # stopped with infra, were it to end
                os.kill(server, signal.SIGCONT)
        assert not done, task.exception()
        assert _answers(redis)
    finally:
        task.cancel()
        await asyncio.wait({task})
    assert not held(root, INFRA_LOCK)


async def test_init_is_refused_while_web_runs(tmp_path):
    root = tmp_path / "space"
    _, done, task = await _opened(root)
    _, wdone, wtask = await _served(root)
    try:
        # Web outlives the kernel that served it: its lock alone refuses init.
        await _close(done, task)
        with pytest.raises(Refused, match="the web of this space runs"):
            await nu.arun(local.init(root))
    finally:
        await _close(wdone, wtask)
    await nu.arun(local.init(root))


async def test_web_is_refused_with_no_kernel_running(tmp_path):
    root = tmp_path / "space"
    await nu.arun(local.init(root))
    refusal = "the kernel of this space is not running: start it first"
    for up in (False, True):
        # With infra up or not: web needs a kernel, and infra alone is none.
        held = await _infra(root) if up else None
        try:
            started = time.monotonic()
            with pytest.raises(Refused) as refused:
                await nu.arun(local.web(root, port=_free_port(), static=None, extensions=()))
            assert str(refused.value) == refusal
            # No kernel lock held: only the short grace for one starting beside it.
            assert time.monotonic() - started < 10
        finally:
            if held is not None:
                await _close(*held[1:])
    _free(root, WEB_LOCK, "web")
    assert not _answers(data_dir(root) / REDIS_DIR)


async def test_the_kernel_is_refused_with_no_infra_running(tmp_path):
    root = tmp_path / "space"
    await nu.arun(local.init(root))
    started = time.monotonic()
    with pytest.raises(Refused) as refused:
        await nu.arun(local.kernel(root, spares=0))
    assert str(refused.value) == "infra of this space is not running: start it first"
    # No infra lock held: only the grace, refused before the kernel's lock or log.
    assert time.monotonic() - started < 10
    assert not (data_dir(root) / KERNEL_LOG).exists()
    _free(root, KERNEL_LOCK, "kernel")


async def test_the_kernel_waits_for_infra_coming_up(tmp_path):
    """Infra's lock held, its server not up yet: the kernel waits past its grace, then comes up."""
    root = tmp_path / "space"
    await nu.arun(local.init(root))
    server = nustd.redis.server.RedisServer(data_dir=data_dir(root) / REDIS_DIR)
    starting = threading.Timer(3.0, server.setup, args=(None,))
    async with _locked(root, INFRA_LOCK, "infra"):
        try:
            started = time.monotonic()
            starting.start()
            _, done, task = await _kernel(root)
            assert time.monotonic() - started >= 3.0
            await _close(done, task)
        finally:
            starting.join()
            server.cleanup()


async def test_web_hears_again_once_a_stopped_kernel_is_back(tmp_path):
    """Infra outlives the kernel; web stays up, and a write of web's reaches the next kernel."""
    root = tmp_path / "space"
    _, idone, itask = await _infra(root)
    try:
        _, done, task = await _kernel(root)
        wctx, wdone, wtask = await _served(root)
        try:
            await _close(done, task)
            assert _answers(data_dir(root) / REDIS_DIR)
            assert not wtask.done(), "web went down with the kernel"
            ctx, done, task = await _kernel(root)
            try:
                made = fixed.plane(ROOT_ID, ASYNC, id="p_back", name="Back")
                await nu.arun(nuspace.atomic(made), wctx)
                asked = nu.let(
                    lambda r: nuspace.run.add(nuspace.Cell.from_id("p_back"), into=r) >> nu.Noop(),
                    r="",
                )
                await nu.arun(nuspace.atomic(asked), wctx)
                runs = Space.run_indexes.live_by_node["p_back"].ids
                ids = await _until(wctx, nu.list(runs.keys()), lambda rs: len(rs) == 1)
                await _until(ctx, Space.runs[ids[0]].started_at.exists(), bool)
            finally:
                await _close(done, task)
        finally:
            await _close(wdone, wtask)
    finally:
        await _close(idone, itask)


async def test_each_driver_logs_to_its_own_file(tmp_path):
    root = tmp_path / "space"
    _, done, task = await _opened(root)
    _, wdone, wtask = await _served(root)
    await _close(wdone, wtask)
    await _close(done, task)
    infra_log = (data_dir(root) / INFRA_LOG).read_text()
    kernel_log = (data_dir(root) / KERNEL_LOG).read_text()
    web_log = (data_dir(root) / WEB_LOG).read_text()
    assert "infra up" in infra_log
    assert "infra down" in infra_log
    assert f"kernel up on {socket.gethostname()}, pid {os.getpid()}" in kernel_log
    assert "kernel down" in kernel_log
    assert "web up" in web_log
    assert "web down" in web_log
    # One process here, so the kernel's file hears web too; web's file only its own run.
    assert "kernel" not in web_log


# --- The notifier ---------------------------------------------------------------------


def _answers(path: Path) -> bool:
    return ping(socket_path_at(path), 0.2)


def test_the_server_goes_with_its_owner_however_it_ends(tmp_path):
    path = tmp_path / "redis"
    server = nustd.redis.server.RedisServer(data_dir=path)
    server.setup(None)
    try:
        assert _answers(path)
    finally:
        server.cleanup()
    assert not _answers(path)
    # Killed: the keeper stops the server with its owner.
    owner = subprocess.Popen(  # noqa: S603
        [sys.executable, "-c", _HOLD_SERVED, str(path)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        assert owner.stdout.readline().strip() == "up"
        assert _answers(path)
        owner.kill()
        owner.wait()
        deadline = time.monotonic() + 10
        while _answers(path) and time.monotonic() < deadline:
            time.sleep(0.05)
        assert not _answers(path)
    finally:
        owner.kill()


#: A process serving the notifier at argv[1] until its stdin closes or it is killed.
_HOLD_SERVED = """
import sys
from nustd.redis.server.resources import RedisServer
s = RedisServer(data_dir=sys.argv[1])
s.setup(None)
print("up", flush=True)
sys.stdin.read()
s.cleanup()
"""


def test_a_requirement_refuses_after_its_grace_and_waits_for_one_coming_up(tmp_path):
    path = tmp_path / "redis"
    up = Answers(str(path))
    started = time.monotonic()
    with pytest.raises(Refused, match="start one"):
        term = required(up, "start one", wait=5.0, waiting=nu.Literal(False), grace=0.3)
        asyncio.run(nu.arun(term))
    # Nothing on its way: refused once the grace is out, not at the end of the wait.
    assert 0.3 <= time.monotonic() - started < 3
    server = nustd.redis.server.RedisServer(data_dir=path)
    starting = threading.Timer(0.5, server.setup, args=(None,))
    starting.start()
    try:
        asyncio.run(nu.arun(required(up, "start one", wait=10.0)))
        assert _answers(path)
    finally:
        starting.join()
        server.cleanup()


async def test_a_requirement_waits_on_the_loop_while_it_is_on_its_way():
    flag = {"up": False, "coming": True}
    up = nu.host(lambda: flag["up"], name="Up")
    coming = nu.host(lambda: flag["coming"], name="Coming")
    loop = asyncio.get_running_loop()
    loop.call_later(0.3, flag.update, {"up": True})
    req = required(up(), "start it", wait=5.0, waiting=coming())
    nu.validate(nu.compile(req))
    await nu.arun(req)
    flag.update(up=False, coming=False)
    with pytest.raises(Refused, match="start it"):
        await nu.arun(req)


async def test_a_requirements_times_and_refusal_are_values_read_when_it_runs():
    """The wait, the grace and the refusal from a frame: nothing about them is fixed at build."""
    never = nu.host(lambda: False, name="Never")
    coming = nu.host(lambda: False, name="NotComing")

    def body(wait: nu.ObjectRef, grace: nu.ObjectRef, why: nu.ObjectRef) -> nu.Nu:
        return required(never(), nu.Str(why), wait=wait, waiting=coming(), grace=grace)

    term = nu.let(body, wait=5.0, grace=0.2, why="computed refusal")
    started = time.monotonic()
    with pytest.raises(Refused, match="computed refusal"):
        await nu.arun(term)
    # Nothing on its way: refused once the grace read from the frame is out.
    assert 0.2 <= time.monotonic() - started < 3


def test_served_is_nustds_own_server(tmp_path):
    assert isinstance(served(tmp_path / "redis"), nu.Provide)


# --- local.run ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("error", "code", "said"),
    [
        (Refused("a web runs"), REFUSED, "was refused (a web runs)"),
        (nustd.pool.Cancelled(), 0, "was interrupted"),
        (nustd.pool.CarrierGone(cause="crashed", exitcode=-9), 137, "exited (137, crashed)"),
        (nustd.pool.CarrierGone(exitcode=3), 3, "exited (3, gone)"),
        (nustd.pool.CarrierGone(), 1, "exited (1, gone)"),
        (ValueError("bad"), 1, "failed (ValueError: bad)"),
    ],
)
def test_a_drivers_end_maps_to_runs_status_and_how_it_is_said(error, code, said):
    def raised() -> None:
        raise error

    told = nu.TryCatch(nu.host(raised, name="Raised")(), catch=ended)
    assert nu.run(told)[0] == (code, said)


def _tree(pid: int) -> dict[int, str]:
    """``pid``'s descendants, pid to command line."""
    out = subprocess.run(["ps", "-eo", "pid,ppid,args"], capture_output=True, text=True).stdout  # noqa: S607
    rows = [line.split(None, 2) for line in out.splitlines()[1:]]
    kids: dict[int, list[tuple[int, str]]] = {}
    for r in rows:
        if len(r) == 3:
            kids.setdefault(int(r[1]), []).append((int(r[0]), r[2]))
    found, todo = {}, [pid]
    while todo:
        for child, args in kids.get(todo.pop(), []):
            found[child] = args
            todo.append(child)
    return found


def _alive(pids) -> list[int]:
    """Those of ``pids`` still running: not gone, and not a zombie waiting for its parent."""
    out = subprocess.run(["ps", "-eo", "pid,stat"], capture_output=True, text=True).stdout  # noqa: S607
    running = {
        int(r[0]) for r in (line.split() for line in out.splitlines()[1:]) if "Z" not in r[1]
    }
    return [p for p in pids if p in running]


#: The lock each of ``run``'s workers takes, by what runs in it: its record names the worker's pid.
_LOCKS = {"kernel": KERNEL_LOCK, "web": WEB_LOCK}


def _child(
    pid: int, root: Path, what: str, *, not_: int | None = None, timeout: float = 30.0
) -> int:
    """The pid of ``run``'s worker ``what`` (``kernel``, ``web``), once one holds its lock (other than ``not_``).

    Both are workers of one pool, titled alike: the lock each takes on the
    space names which is which.
    """
    deadline = time.monotonic() + timeout
    lock = data_dir(root) / _LOCKS[what]
    while time.monotonic() < deadline:
        with contextlib.suppress(OSError, ValueError):
            record = holder(lock)
            child = None if record is None else record["pid"]
            if child is not None and child != not_ and child in _tree(pid) and _alive([child]):
                return child
        time.sleep(0.1)
    msg = f"no {what} child came up"
    raise AssertionError(msg)


def _gone(pids, timeout: float = 20.0) -> list[int]:
    deadline = time.monotonic() + timeout
    while _alive(pids) and time.monotonic() < deadline:
        time.sleep(0.1)
    return _alive(pids)


#: ``local.run`` on argv[1], web on the port argv[2]; prints the kernel's status it records.
_RUN = """
import sys
import nu
import nustd.webbrowser
from nuspace.space import local
class Out(nu.Shape):
    code = nu.IntRef.slot()
class Seen(nustd.webbrowser.Browser):
    def open(self, url):
        print("tab", url, flush=True)
nu.eval_in_loop(nu.compile(local.init(sys.argv[1])), nu.Context())
term = local.run(sys.argv[1], into=Out.code, port=int(sys.argv[2]), static=None,
                 extensions=(), spares=0)
out = {}
nu.eval_in_loop(nu.compile(nu.Provide(Seen, kwargs={}, body=term)), nu.Context().bind(dict, out, Out))
print("exited", out.get("code"), flush=True)
"""


def test_run_restarts_a_killed_web_and_a_killed_kernel_infra_up_till_the_end(tmp_path):
    root = tmp_path / "space"
    env = dict(os.environ, NUSPACE_TELEMETRY="0")
    port = _free_port()
    run = subprocess.Popen(  # noqa: S603
        [sys.executable, "-c", _RUN, str(root), str(port)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        start_new_session=True,
        env=env,
    )
    said: list[str] = []

    def reading() -> None:
        for line in run.stdout:
            said.append(line.decode())

    reader = threading.Thread(target=reading, daemon=True)
    reader.start()
    seen: set[int] = set()
    try:
        kernel = _child(run.pid, root, "kernel")
        web = _child(run.pid, root, "web")
        _live_runs(root)
        # Web's first start serves: run opened its tab on it (a web killed before it answers
        # can leave the opener between its two looks at the port, and no tab opens at all).
        deadline = time.monotonic() + 30
        while not any(line.startswith("tab ") for line in said):
            assert time.monotonic() < deadline, f"no tab on web's first start: {said}"
            time.sleep(0.1)
        seen |= set(_tree(run.pid))
        os.kill(web, signal.SIGKILL)
        _child(run.pid, root, "web", not_=web)
        assert _child(run.pid, root, "kernel") == kernel
        seen |= set(_tree(run.pid))
        # The new web is up: it logged its start.
        deadline = time.monotonic() + 30
        while (data_dir(root) / WEB_LOG).read_text().count("web up") < 2:
            assert time.monotonic() < deadline, "the new web never came up"
            time.sleep(0.1)
        redis = data_dir(root) / REDIS_DIR
        assert _answers(redis)
        web_now = _child(run.pid, root, "web")
        # The kernel killed: a new one in a fresh worker, run and web go on.
        os.kill(kernel, signal.SIGKILL)
        again = _child(run.pid, root, "kernel", not_=kernel, timeout=60)
        assert _child(run.pid, root, "web") == web_now
        seen |= set(_tree(run.pid))
        # The new kernel's open runs every booted plane again: its reap ended what the lost one left.
        _live_runs(root)
        assert _answers(redis)
        assert run.poll() is None
        _ctrl_c(run.pid)
        run.wait(timeout=60)
        assert again
    finally:
        if run.poll() is None:
            os.killpg(run.pid, signal.SIGKILL)
            run.wait()
        reader.join(10)
    said = "".join(said)
    # One tab, opened by run beside web's first start: the restarted web opens none.
    assert said.count("tab ") == 1, said
    assert f"tab http://localhost:{port}\n" in said
    assert "web exited (137, crashed), starting it again" in said
    assert "the kernel exited (137, crashed), starting it again" in said
    assert "stopping web" not in said
    assert _gone(seen) == [], [_tree(p) for p in seen]
    assert not _answers(redis)
    assert _redis_procs(redis) == []


# --- nuspace run, Ctrl+C and SIGTERM ------------------------------------------------------


def _nuspace_run(root: Path, *args: str) -> subprocess.Popen:
    """``nuspace run`` on ``root`` with ``args``, in a session of its own."""
    env = dict(os.environ, NUSPACE_TELEMETRY="0")
    return subprocess.Popen(  # noqa: S603
        [sys.executable, "-m", "nuspace._cli", "run", *args, str(root)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        start_new_session=True,
        env=env,
    )


async def _alive_runs(root: Path) -> list[str]:
    """The live runs of the space a kernel runs, once every plane its open runs has one, started.

    Close and reap end only what was started: so wait until every one is.
    """
    _, runs, _, _ = await _apoll(root, _runs_up(), _all_up(), stores=stores.CORE)
    return runs


def _live_runs(root: Path) -> list[str]:
    """:func:`_alive_runs`, off any loop."""
    return asyncio.run(_alive_runs(root))


def _ctrl_c(pid: int) -> None:
    """Ctrl+C: it reaches the terminal's group, run's own, not its children's."""
    os.killpg(pid, signal.SIGINT)


def _kill(pid: int) -> None:
    """``kill``: SIGTERM to run alone."""
    os.kill(pid, signal.SIGTERM)


def _ctrl_c_twice(pid: int) -> None:
    """An impatient Ctrl+C: the second only says the close is under way, it does not cut it."""
    _ctrl_c(pid)
    time.sleep(0.3)
    _ctrl_c(pid)


@pytest.mark.parametrize(
    "stop", [_ctrl_c, _kill, _ctrl_c_twice], ids=["ctrl_c", "sigterm", "ctrl_c_twice"]
)
def test_nuspace_run_stops_on_ctrl_c_or_sigterm_ends_what_is_live_and_leaves_no_process(
    tmp_path, stop
):
    root = tmp_path / "space"
    _make(root)
    run = _nuspace_run(root, "--no-browser", "-p", str(_free_port()))
    try:
        runs = _live_runs(root)
        _child(run.pid, root, "web")
        up = _tree(run.pid)
        assert up, "the space never came up"
        stop(run.pid)
        out, _ = run.communicate(timeout=60)
    finally:
        if run.poll() is None:
            os.killpg(run.pid, signal.SIGKILL)
            run.wait()
    assert run.returncode == 0, out.decode()
    assert "Stopped" in out.decode()
    assert "nuspace close" not in out.decode()
    assert _gone(up) == [], {p: up[p] for p in _alive(up)}
    # The cancelled kernel arms and the close did not end anything twice.
    rows = _read(root, Space.runs.extract(), stores=stores.CORE)
    assert {(rows[r]["exit"], rows[r]["error"]) for r in runs} == {(EXIT_INTERRUPTED, CLOSED)}
    live = _read(root, Space.run_indexes.live.extract(), stores=stores.CORE)
    # Only asks stay live, never started, for the next kernel: web's wakes may land just before the stop.
    left = {r: rows[r] for r in live}
    assert all(row.get("started_at") is None for row in left.values()), left
    # Nothing left running in any run: no exec live.
    sheets = _read(root, Space.execs.extract(), stores=stores.CORE)
    assert all(sheet["live"] == {} for sheet in sheets.values()), sheets
    assert not _answers(data_dir(root) / REDIS_DIR)


@pytest.mark.filterwarnings("ignore:This process .* is multi-threaded:DeprecationWarning")
def test_closing_the_terminal_of_nuspace_run_stops_it_as_ctrl_c_does(tmp_path):
    """The terminal window closes: SIGHUP to its session, and every write to it fails after.

    Run closes as for Ctrl+C: what is live ends interrupted, nothing is left.
    """
    root = tmp_path / "space"
    _make(root)
    env = dict(os.environ, NUSPACE_TELEMETRY="0")
    argv = [
        sys.executable,
        "-m",
        "nuspace._cli",
        "run",
        "--no-browser",
        "-p",
        str(_free_port()),
        str(root),
    ]
    pid, fd = pty.fork()
    if pid == 0:  # the child: run under the terminal, as a shell would start it
        os.execve(sys.executable, argv, env)  # noqa: S606 -- our own interpreter, fixed argv

    # Read what run says, so it never blocks on a full terminal. Stopped
    # before the close: a read blocked on the fd would keep it open.
    closing = threading.Event()

    def reading() -> None:
        with contextlib.suppress(OSError):
            while not closing.is_set():
                if select.select([fd], [], [], 0.05)[0] and not os.read(fd, 65536):
                    return

    reader = threading.Thread(target=reading, daemon=True)
    reader.start()
    status = None
    try:
        runs = _live_runs(root)
        _child(pid, root, "web")
        up = _tree(pid)
        closing.set()
        reader.join()
        os.close(fd)
        deadline = time.monotonic() + 60
        while status is None and time.monotonic() < deadline:
            done, code = os.waitpid(pid, os.WNOHANG)
            status = os.waitstatus_to_exitcode(code) if done else None
            time.sleep(0.05)
    finally:
        if status is None:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
    assert status == 0
    assert _gone(up) == [], {p: up[p] for p in _alive(up)}
    rows = _read(root, Space.runs.extract(), stores=stores.CORE)
    assert {(rows[r]["exit"], rows[r]["error"]) for r in runs} == {(EXIT_INTERRUPTED, CLOSED)}
    sheets = _read(root, Space.execs.extract(), stores=stores.CORE)
    assert all(sheet["live"] == {} for sheet in sheets.values()), sheets
    assert not _answers(data_dir(root) / REDIS_DIR)


async def test_a_kernel_killed_mid_run_is_reaped_lost_at_the_next_start(tmp_path, capfd):
    """SIGKILL, as a crash: no close runs, so the reopen's reap ends what was started, lost."""
    root = tmp_path / "space"
    await nu.arun(local.init(root))
    run = _nuspace_run(root, "--headless")
    try:
        # Reap ends only what was started: an ask still pending is the next kernel's to start.
        runs = await _alive_runs(root)
    finally:
        os.killpg(run.pid, signal.SIGKILL)
        run.wait()
    capfd.readouterr()
    ctx, done, task = await _opened(root)
    try:
        err = capfd.readouterr().err
        for r in runs:
            assert f"nuspace reap: run {r} of cell " in err
        # The reap runs beside this body: its warnings come first, its one commit after the kills.
        ended = Space.runs.extract()
        await _until(ctx, ended, lambda rows: all(rows[r].get("ended_at") for r in runs))
        ended, sheets = await _ended(ctx, runs)
        assert {(r["exit"], r["error"]) for r in ended.values()} == {(EXIT_LOST, LEFT_OVER)}
        assert {c["exit"] for s in sheets.values() for c in s["cells"].values()} <= {EXIT_LOST}
        assert all(sheet["live"] == {} for sheet in sheets.values()), sheets
    finally:
        done.set()
        await asyncio.wait_for(task, 15)


# --- Imports ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("imported", "absent"),
    [
        ("nuspace", ("starlette", "uvicorn", "click", "nuspace._telemetry")),
        ("nuspace.space", ("starlette", "uvicorn", "click")),
    ],
)
def test_importing_nuspace_or_the_space_pulls_in_no_server_and_no_cli(imported, absent):
    code = f"import sys, {imported}\nprint(sorted(m for m in {absent!r} if m in sys.modules))"
    out = subprocess.run(  # noqa: S603 -- our own interpreter, a fixed script
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert out.stdout.strip() == "[]"
