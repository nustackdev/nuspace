"""``Cell``: a cell by path, resolved when it runs; its exits; a run's own cell through Here.

Arithmetic appends a segment and reads nothing. Resolving is strict: a
name or an id that finds nothing raises ``Missing``, from every exit. A
run's own cell is ``Cell.from_entry(Here.cell)``, Here bound here with
:func:`inside` as the kernel binds it around a cell run.
"""

from __future__ import annotations

import pytest
from _support import fixed
from _support.contents import NoteContent
from virtuals.container import container_ops

import nu
import nuspace
import nustd.kv
from nu.lang import is_null, wire
from nuspace import Cell
from nuspace.errors import Missing
from nuspace.kernel.here import Here, inside
from nuspace.shapes import ROOT, Space, State


STORES = ("memory", "sqlite")


class Counter(nu.Shape):
    """A program's own shape, no scope base."""

    value = nustd.kv.IntRef.slot()


class Prefs(nu.Shape):
    theme = nustd.kv.StrRef.slot()


async def do(store, term):
    return await store.run(nuspace.atomic(term))


@pytest.fixture
async def space(store):
    """``/team`` (id ``p``) with cells ``summary`` (``c1``) and ``notes`` (``c2``), and ``/team/sub``."""
    await do(
        store,
        fixed.plane(ROOT, "s", id="p", name="team")
        >> fixed.cell("p", "s", id="c1", name="summary")
        >> fixed.cell("p", "s", id="c2", name="notes")
        >> fixed.plane("p", "s", id="q", name="sub")
        >> fixed.cell("q", "s", id="c3", name="deep"),
    )
    return store


def entry_of(cell: Cell) -> nu.Nu:
    return nu.List.of(cell.container, cell.id)


# --- Arithmetic: a segment appended, nothing read ------------------------------------------


def test_arithmetic_appends_one_segment_and_reads_nothing():
    team = Cell.from_path("/team")

    def segments(cell):
        assert isinstance(cell, Cell)
        return nu.run(cell)[0]

    assert segments(team) == ["/team"]
    assert segments(team / "notes") == ["/team", "notes"]
    assert segments(team["notes"]) == ["/team", "notes"]
    assert segments(team.parent()) == ["/team", ".."]
    assert segments(team / (nu.Str("no") + "tes")) == ["/team", "notes"]
    assert segments(Cell.from_id("c3")) == ["@c3"]
    assert segments(Cell.from_entry("q", "c1")) == [["q", "c1"]]
    assert segments(Cell(nu.List.of("/", "team"))) == ["/", "team"]
    # A bad literal is a run-time error, like any segment: nothing is parsed at build.
    assert isinstance(Cell.from_path("a//b"), Cell)


def test_a_cell_travels_as_a_term():
    term = Cell.from_path("/team") / nu.Str("x")
    assert isinstance(wire.loads(wire.dumps(term)), Cell)
    held = Cell.from_entry(Here.cell).state(Counter).value.set(1) >> Cell.from_path("/team").entity(
        NoteContent
    )["t"].body.set("x")
    assert isinstance(wire.loads(wire.dumps(held)), nu.Nu)


# --- Resolving ----------------------------------------------------------------------------------


async def test_literal_and_term_segments_resolve_alike(space):
    store = space
    team = Cell.from_path("/team")
    assert await store.read(team.id) == "p"
    assert await store.read(Cell.from_path("/").id) == ROOT
    assert await store.read((team / "sub" / "deep").id) == "c3"
    assert await store.read((team / "sub/deep").id) == "c3"
    assert await store.read((team / (nu.Str("su") + "b") / "deep").id) == "c3"
    assert await store.read(Cell.from_path(nu.Str("/team/") + "notes").id) == "c2"
    assert await store.read(Cell(nu.List.of("/", nu.Str("team"), "summary")).id) == "c1"
    # .. after a name cancels; an anchor anywhere resets.
    assert await store.read((team / "summary" / ".." / "notes").id) == "c2"
    assert await store.read((team / "@c3").id) == "c3"
    assert await store.read((team / "@c3" / "/").id) == ROOT


async def test_an_id_anchor_climbs_its_canonical_parents(space):
    store = space
    assert await store.read(Cell.from_id("c3").id) == "c3"
    assert await store.read(Cell.from_path("@q/deep").id) == "c3"
    assert await store.read(Cell.from_id("c3").parent().id) == "q"
    assert await store.read(Cell.from_path("@c3/../..").id) == "p"
    assert await store.read(Cell.from_path("@c3/../../notes").id) == "c2"
    assert await store.read(Cell.from_id(nu.Str("c3")).parent().parent().id) == "p"


async def test_an_entry_anchor_keeps_the_plane_it_was_reached_through(space):
    store = space
    await do(store, nuspace.cell.link(Cell.from_id("c1"), "q", name="again"))
    # Canonical: the oldest live entry. Through q: q.
    assert await store.read(entry_of(Cell.from_id("c1"))) == ["p", "c1"]
    assert await store.read(entry_of(Cell.from_entry("q", "c1"))) == ["q", "c1"]
    assert await store.read(Cell.from_entry("q", "c1").parent().id) == "q"
    assert await store.read((Cell.from_entry(["root", "p", "q", "c1"]) / "../deep").id) == "c3"
    term = Cell.from_entry(nu.Str("q"), nu.Str("c1")).parent()
    assert await store.read(term.id) == "q"
    with pytest.raises(Missing, match="is not on plane"):
        await store.read(Cell.from_entry("q", "c2").id)


async def test_resolving_is_strict(space):
    store = space
    with pytest.raises(Missing, match="no cell nope under p"):
        await store.read(Cell.from_path("/team/nope").id)
    with pytest.raises(Missing, match="no cell x under c1"):
        await store.read(Cell.from_path("/team/summary/x").id)
    with pytest.raises(Missing, match="no cell zz"):
        await store.read(Cell.from_id("zz").id)
    with pytest.raises(Missing, match="nothing above /"):
        await store.read(Cell.from_path("@p/../..").id)
    with pytest.raises(ValueError, match="cell path"):
        await store.read(Cell.from_path(nu.Str("a//b")).id)
    with pytest.raises(ValueError, match="no anchor"):
        await store.read(Cell.from_path("notes").id)
    # A removed entry no longer resolves by name.
    await do(store, nuspace.cell.remove(Cell.from_id("c2")))
    with pytest.raises(Missing):
        await store.read(Cell.from_path("/team/notes").id)


async def test_state_through_a_path_that_finds_nothing_raises(space):
    store = space
    gone = Cell.from_path("/team/nobody").state(Counter).value
    with pytest.raises(Missing, match="no cell nobody"):
        await store.read(gone)
    with pytest.raises(Missing):
        await do(store, gone.set(1))
    with pytest.raises(Missing):
        await do(store, Cell.from_path("/nobody/x").entity(NoteContent)["x"].body.set("x"))
    with pytest.raises(Missing):
        await store.read(Cell.from_id("nope").state(Counter).value)
    # A state slot never written reads NULL, as before.
    assert is_null(await store.read(Cell.from_id("c3").state(Counter).value))


# --- Exits --------------------------------------------------------------------------------------


async def test_the_exits_read_through_the_resolved_entry(space):
    store = space
    notes = Cell.from_path("/team/notes")
    # The Cell itself yields its segments; the exits resolve them.
    assert await store.read(notes) == ["/team/notes"]
    assert type(await store.read(notes.node())).__name__ == "LazyDictView"
    assert await store.read(notes.where) == ["p", "c2"]
    assert await store.read(Cell.from_id("c2").entry().name) == "notes"
    assert await store.read(notes.node().kind) == await store.read(Space.nodes["c2"].kind)
    assert await store.read(notes.entry().name) == "notes"
    assert await store.read(Cell.from_path("/team/sub").container) == "p"
    assert await store.read(Cell.from_path("/").container) == ""
    await do(
        store,
        notes.state(Counter).value.set(3)
        >> Cell.from_path("/team").state(Prefs).theme.set("dark")
        >> Cell.from_path("/").state(Prefs).theme.set("light")
        >> notes.entity(NoteContent)["t"].body.set("hey"),
    )
    assert await store.read(Counter.value.with_parent(State.nodes["c2"])) == 3
    assert await store.read(Prefs.theme.with_parent(State.nodes["p"])) == "dark"
    assert await store.read(Prefs.theme.with_parent(State.nodes[ROOT])) == "light"
    assert await store.read(Cell.from_path("@q/..").state(Prefs).theme) == "dark"
    assert await store.read(nu.list(notes.entity(NoteContent).keys())) == ["t"]
    # State follows the node: a rename or a move leaves it where it was.
    await do(
        store,
        nuspace.cell.rename(Cell.from_id("c2"), "jots") >> nuspace.cell.transfer(Cell.from_id("c2"), "q"),
    )
    assert await store.read(Cell.from_path("/team/sub/jots").state(Counter).value) == 3


async def test_a_path_state_inside_atomic_reads_space_from_a_snapshot(space):
    """One State commit: the path is read from Space, nothing is written there."""
    store = space
    await do(store, Cell.from_path("/team/summary").state(Counter).value.set(1))
    term = nuspace.atomic(Cell.from_path("/team/summary").state(Counter).value.set(2))
    assert isinstance(term, nustd.kv.RetryOnConflict)
    await store.run(term)
    assert await store.read(Counter.value.with_parent(State.nodes["c1"])) == 2


# --- Cost: bounded by depth, never by the space's size -----------------------------------


async def test_resolving_reads_no_more_as_the_space_grows(store, monkeypatch):
    scanned = []
    strict, absent = container_ops._strict_child_scan, container_ops.scan_or_absent

    def counted(original):
        def scan(*args, **kwargs):
            for row in original(*args, **kwargs):
                scanned.append(row)
                yield row

        return scan

    monkeypatch.setattr(container_ops, "_strict_child_scan", counted(strict))
    monkeypatch.setattr(container_ops, "scan_or_absent", counted(absent))

    async def cost(width, tag):
        top, mid = f"{tag}top", f"{tag}mid"
        await do(
            store,
            fixed.plane(ROOT, "s", id=top, name=top)
            >> fixed.plane(top, "s", id=mid, name="mid")
            >> nu.Sequential(
                *(fixed.cell(mid, "s", id=f"{tag}c{i}", name=f"c{i}") for i in range(width))
            ),
        )
        rows = []
        for term in (
            Cell.from_path(f"/{top}/mid/c0").id,
            Cell.from_path(f"@{tag}c0/../..").id,
            Cell.from_path(f"/{top}/mid/c0").state(Counter).value.fallback(0),
        ):
            scanned.clear()
            await store.run(nuspace.atomic(term))
            rows.append(len(scanned))
        return rows

    assert await cost(3, "n") == await cost(40, "w")


# --- A run's own cell, through Here ---------------------------------------------------------


async def test_relative_paths_start_at_the_running_cell_as_reached(space):
    store = space
    here = Cell.from_entry(Here.cell)
    read = nu.List.of(here.id, (here / "../notes").id, here.parent().id, (here / "../sub/deep").id)
    c1 = Cell.from_id("c1")
    assert await store.run(inside(nuspace.atomic(read), cell=c1)) == ["c1", "c2", "p", "c3"]
    # Under a leaf there is nothing: a sibling is ../notes.
    with pytest.raises(Missing, match="no cell notes under c1"):
        await store.run(inside(nuspace.atomic((here / "notes").id), cell=c1))
    # A plane's own run: . is the plane.
    assert await store.run(inside(nuspace.atomic((here / "sub").id), cell=Cell.from_id("p"))) == "q"
    # .. follows the chain the run was reached through, not the canonical parent.
    await do(store, nuspace.cell.link(c1, "q", name="again"))
    up = inside(nuspace.atomic(here.parent().id), cell=Cell.from_entry(["root", "p", "q", "c1"]))
    assert await store.run(up) == "q"
    # Outside a run there is no Here; absolute paths and ids work anywhere.
    with pytest.raises(LookupError):
        await store.read((here / "notes").id)
    assert await store.read(Cell.from_path("/team").id) == "p"
    assert await store.read(Cell.from_id("c3").parent().id) == "q"


async def test_this_cell_and_its_plane_through_here(space):
    store = space
    here = Cell.from_entry(Here.cell)
    mine = here.state(Counter).value
    shared = here.parent().state(Counter).value
    step = mine.set(mine.fallback(0) + 1) >> shared.set(7)
    await store.run(inside(nuspace.atomic(step), cell=Cell.from_id("c1")))
    await store.run(inside(nuspace.atomic(step), cell=Cell.from_id("c1")))
    assert await store.read(State.nodes.extract()) == {"c1": {"value": 2}, "p": {"value": 7}}
    own = here.state(Counter).value.set(8) >> here.parent().state(Prefs).theme.set("up")
    await store.run(inside(nuspace.atomic(own), cell=Cell.from_id("q")))
    assert await store.read(Counter.value.with_parent(State.nodes["q"])) == 8
    assert await store.read(Prefs.theme.with_parent(State.nodes["p"])) == "up"
    own = here.entity(NoteContent)["title"].body
    await store.run(inside(nuspace.atomic(own.set("hey")), cell=Cell.from_id("c1")))
    assert await store.read(Cell.from_path("/team/summary").entity(NoteContent)["title"].body) == "hey"


async def test_inside_binds_the_chain_its_cellref_reaches(space):
    store = space
    read = nu.List.of(Here.cell, Here.run, Here.env)
    held = inside(read, cell=Cell.from_entry(["root", "p", "c1"]), run="r", env={"web": {"sid": "s"}})
    assert await store.run(held) == [["root", "p", "c1"], "r", {"web": {"sid": "s"}}]
    assert await store.run(inside(Here.cell, cell=Cell.from_id("c3"))) == ["root", "p", "q", "c3"]
    by_path = inside(Here.cell, cell=Cell.from_path("/team/sub/deep"))
    assert await store.run(by_path) == ["root", "p", "q", "c3"]
    with pytest.raises(Missing):
        await store.run(inside(Here.cell, cell=Cell.from_entry(["root", "p", "nope"])))
