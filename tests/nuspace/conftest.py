"""The spaces of the tests, held open for a whole test.

- ``space``: in memory. ``open_store`` opens one on any other store.
- ``cells``: also tells which keys were read and what a watch heard.
- ``runs``: makes cells with a Spec and runs them.
- ``traced`` and ``small_and_large``: count what goes in and out of the store.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass, field

import pytest
from cell_model import open_cells
from run_model import Runs
from space_model import Labels, check_store
from virtuals import Navigator
from virtuals.codecs import BinaryCodec
from virtuals.storages.sqlite import SQLiteStorage

import nu
import nustd.kv as kv
from nuspace.cell import Cell, add
from nuspace.store import ROOT, Space, init_space
from nustd.kv import presets


class Made(nu.Shape):
    """Where ``made`` lets an op put the id."""

    id = nu.StrRef.slot()


MADE = nu.compile(Made.id)
STORED = nu.compile(
    kv.atomic(
        nu.Dict.of(
            nodes=Space.nodes, entries=Space.entries, content=Space.content, indexes=Space.indexes
        )
    )
)


@dataclass
class OpenSpace:
    """A space to run terms against."""

    ctx: nu.Context
    sync: bool = False
    #: What ``space_model.Labels`` is bound to.
    memory: dict = field(default_factory=dict)

    async def run(self, term):
        """Evaluate ``term`` as it is."""
        if self.sync:
            return nu.run(term, self.ctx)[0]
        return (await nu.arun(term, self.ctx))[0]

    async def made(self, op, *args, **kwargs):
        """Run an op that takes ``into=`` and return the id."""
        await self.run(op(*args, into=Made.id, **kwargs))
        return await self._read(MADE)

    async def _read(self, program):
        """The same as ``run`` for what is compiled once, as it is read all the time."""
        if self.sync:
            return nu.eval(program, self.ctx)[0]
        return (await nu.aeval(program, self.ctx))[0]

    async def stored(self):
        """Everything stored but ``info``, once it is found to agree. Children are lists, in order."""
        stored = await self._read(STORED)
        check_store(stored)
        entries = {id: {"children": list(e["children"])} for id, e in stored["entries"].items()}
        return stored | {"entries": entries}

    async def tree(self):
        """The names under root, nested, once everything stored is found to agree."""
        stored = await self.stored()

        def under(id):
            children = stored["entries"][id]["children"]
            return {stored["nodes"][child]["name"]: under(child) for child in children}

        return under(ROOT)

    async def refused(self, term, error, match=None):
        """Check that ``term`` raises ``error`` and that nothing stored has changed."""
        before = await self.stored()
        with pytest.raises(error, match=match):
            await self.run(term)
        assert await self.stored() == before


def on(storage, sync=False):
    """A space on ``storage``, not made ready yet."""
    memory = {}
    ctx = nu.Context().bind(Navigator, Navigator(storage), Space)
    return OpenSpace(ctx.bind(dict, {}, Made).bind(dict, memory, Labels), sync, memory)


@pytest.fixture
def open_store(tmp_path):
    """Opens a store by the name of its kind. A new one each time, or the one at ``name``."""
    opened = 0

    @contextmanager
    def open_store(kind, name=None, sync=False):
        nonlocal opened
        opened += 1
        path = str(tmp_path / (name or f"space-{opened}"))
        storage = {
            "memory": lambda: presets.memory_storage(),
            "sqlite": lambda: presets.sqlite_storage(path),
            "lmdb": lambda: presets.lmdb_storage(path, map_size=2**28, sync=False),
        }[kind]()
        with storage as storage:
            yield on(storage, sync)

    return open_store


@pytest.fixture
async def space():
    with kv.memory_storage() as storage:
        space = on(storage)
        await space.run(init_space())
        yield space


@pytest.fixture
async def ids(space):
    """``team`` with ``ideas`` and ``helper``, by name."""
    team = await space.made(add, ROOT, "team")
    ideas = await space.made(add, team, "ideas")
    helper = await space.made(add, team, "helper")
    return {"team": team, "ideas": ideas, "helper": helper}


@pytest.fixture
def cells(request, tmp_path):
    """An empty space, in memory unless a test asks for another storage."""
    with open_cells(getattr(request, "param", "memory"), tmp_path) as cells:
        yield cells


@pytest.fixture
def runs(cells):
    """``cells``, to run some of them."""
    cells.held["log"] = []
    return Runs(cells)


class Traced(OpenSpace):
    """A space that keeps account of its store. It is the codec and the publisher of that store."""

    def __init__(self, path):
        #: Keys and values that went in or out, scanned ones too.
        self.calls = 0
        #: The call to break at, counted from one.
        self.break_at = None
        #: The keys of all commits.
        self.written = set()
        codec = BinaryCodec()
        self.upper_bound_of_prefix = codec.upper_bound_of_prefix
        for name in ("encode_key", "decode_key", "encode_value", "decode_value"):
            setattr(self, name, self._counted(getattr(codec, name)))
        self.storage = SQLiteStorage(path=str(path), codec=self, publisher=self)
        super().__init__(on(self.storage).ctx, sync=True)

    def _counted(self, code):
        def counted(value):
            self.calls += 1
            if self.calls == self.break_at:
                raise OSError("broken on purpose")
            return code(value)

        return counted

    def notify(self, keys):
        """What a store calls with the keys of a commit. They all start with the same ``/``."""
        self.written |= {key[1:] for key in keys}

    def trace(self, term, break_at=None):
        """Run ``term`` with ``calls`` and ``written`` started over."""
        self.calls, self.break_at, self.written = 0, break_at, set()
        try:
            nu.run(term, self.ctx)
        finally:
            self.break_at = None


@pytest.fixture
def traced(tmp_path):
    space = Traced(tmp_path / "traced")
    with space.storage:
        space.trace(init_space())
        yield space


@pytest.fixture(scope="module")
def small_and_large(tmp_path_factory):
    """Two spaces with ``/n1`` among 20 and among 500 siblings, and as many cells below it.

    All of them hold the Spec ``x.spec``.
    """

    def fill(parent, start, stop):
        def named(n):
            return add(parent, nu.Str("n") + nu.str(n), spec="x.spec", version="1")

        return kv.atomic(nu.ForRangeDo(start, stop, named))

    path = tmp_path_factory.mktemp("spaces")
    small, large = Traced(path / "small"), Traced(path / "large")
    with small.storage, large.storage:
        for space, count in ((small, 20), (large, 500)):
            space.trace(
                init_space() >> fill(ROOT, 0, count) >> fill(Cell.from_path("/n1"), 0, count)
            )
        yield small, large
