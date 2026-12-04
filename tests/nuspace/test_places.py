"""Places: the path grammar (``CellPath``), the cell handle (``Cell``), ``nuspace.at``, and state by scope.

A path is pure arithmetic until it is resolved; resolving reads one keyed
get per segment. The state places still build State refs by scope (the
state merge comes next); their bare forms need Here, bound here with
:func:`nuspace.places.inside` as the kernel binds it around a cell run.
"""

from __future__ import annotations

import pickle

import pytest
from _support.contents import NoteContent
from virtuals.container import container_ops

import nu
import nuspace
import nustd.kv
from nu.lang import is_null, wire
from nuspace.errors import Missing
from nuspace.places import Here, inside
from nuspace.shapes import ROOT, Space, State


STORES = ("memory", "sqlite")

at = nuspace.at
Cell = nuspace.Cell
CellPath = nuspace.CellPath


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
        nuspace.plane.add(ROOT, "s", id="p", name="team")
        >> nuspace.cell.add("p", "s", id="c1", name="summary")
        >> nuspace.cell.add("p", "s", id="c2", name="notes")
        >> nuspace.plane.add("p", "s", id="q", name="sub")
        >> nuspace.cell.add("q", "s", id="c3", name="deep"),
    )
    return store


# --- CellPath: pure arithmetic --------------------------------------------------------------


def test_a_path_is_its_anchor_and_its_parts_normalized():
    cases = {
        "/": ("/", ()),
        "/team/notes": ("/", ("team", "notes")),
        "/team/notes/": ("/", ("team", "notes")),
        "notes": (".", ("notes",)),
        "./notes": (".", ("notes",)),
        ".": (".", ()),
        "../main": (".", ("..", "main")),
        "a/../b": (".", ("b",)),
        "a/./b": (".", ("a", "b")),
        "../../x": (".", ("..", "..", "x")),
        "~p_19a": ("~p_19a", ()),
        "~p_19a/notes/draft": ("~p_19a", ("notes", "draft")),
        "~p_19a/..": ("~p_19a", ("..",)),
        "/.init": ("/", (".init",)),
    }
    for spelled, (anchor, parts) in cases.items():
        path = CellPath(spelled)
        assert (path.anchor, path.parts) == (anchor, parts), spelled
    assert str(CellPath("./notes")) == "notes"
    assert str(CellPath("/team/notes/")) == "/team/notes"
    assert str(CellPath(".")) == "."
    assert str(CellPath("~p_19a/notes")) == "~p_19a/notes"
    assert CellPath("a/../b") == CellPath("b")


def test_a_path_refuses_what_the_grammar_does_not_spell():
    for bad in ("", "a//b", "/a//b", "~", "~/x", "a/~p", "/..", "/a/../.."):
        with pytest.raises(ValueError, match="cell path"):
            CellPath(bad)


def test_path_arithmetic_reads_nothing():
    team = CellPath("/team")
    assert team / "notes" == CellPath("/team/notes")
    assert team / "../other" == CellPath("/other")
    assert team / "/x" == CellPath("/x")
    assert team / "~id" == CellPath("~id")
    assert CellPath("/team/notes").parent == team
    assert CellPath("notes").parent == CellPath(".")
    assert CellPath(".").parent == CellPath("..")
    assert CellPath("~id").parent == CellPath("~id/..")
    with pytest.raises(ValueError, match="nothing above /"):
        _ = CellPath("/").parent
    assert (CellPath("/team/notes").name, CellPath("/").name, CellPath("..").name) == (
        "notes",
        "",
        "",
    )
    assert CellPath("/a").is_absolute is True
    assert CellPath("a").is_absolute is False
    assert CellPath("~id/a").is_absolute is False
    assert CellPath("/team/a/b").relative_to("/team") == CellPath("a/b")
    assert CellPath("~id/a").relative_to("~id") == CellPath("a")
    with pytest.raises(ValueError, match="not under"):
        CellPath("/team/a").relative_to("/other")
    with pytest.raises(ValueError, match="not under"):
        CellPath("~id/a").relative_to("/a")
    assert pickle.loads(pickle.dumps(CellPath("~id/a"))) == CellPath("~id/a")  # noqa: S301
    assert {CellPath("a/../b"), CellPath("b")} == {CellPath("b")}


# --- Resolving: one get per segment ------------------------------------------------------


async def test_resolve_walks_names_from_root_an_id_or_a_base(space):
    store = space
    assert await store.read(at("/").chain_term) == [ROOT]
    assert await store.read(at("/team/notes").chain_term) == [ROOT, "p", "c2"]
    assert await store.read(at("/team/sub/deep").id) == "c3"
    assert await store.read(at("~q/deep").chain_term) == [ROOT, "p", "q", "c3"]
    assert await store.read(at("~c3").chain_term) == [ROOT, "p", "q", "c3"]
    team = at("/team")
    assert await store.read(Cell.at("sub/deep", base=team).id) == "c3"
    # .. is lexical: the parent along the chain, not a lookup.
    assert await store.read(Cell.at("../notes", base=at("/team/summary")).id) == "c2"
    assert await store.read(at("~c3/../../notes").id) == "c2"
    # A path term is parsed when it runs.
    assert await store.read(at(nu.Str("/team/") + "notes").id) == "c2"


async def test_resolve_is_strict(space):
    store = space
    with pytest.raises(Missing, match="no cell nope under p"):
        await store.read(at("/team/nope").id)
    with pytest.raises(Missing, match="no cell x under c1"):
        await store.read(at("/team/summary/x").id)
    with pytest.raises(Missing, match="no cell zz"):
        await store.read(at("~zz").id)
    with pytest.raises(Missing, match="nothing above /"):
        await store.read(at("~p/../..").id)
    with pytest.raises(ValueError, match="cell path"):
        await store.read(at(nu.Str("a//b")).id)
    # A removed entry no longer resolves by name.
    await do(store, nuspace.cell.remove("c2"))
    with pytest.raises(Missing):
        await store.read(at("/team/notes").id)


async def test_relative_paths_start_at_the_running_cell(space):
    store = space
    read = nu.List.of(at(".").id, at("../notes").id, at("..").id, at("../sub/deep").id)
    assert await store.run(inside(nuspace.atomic(read), plane="p", cell="c1")) == [
        "c1",
        "c2",
        "p",
        "c3",
    ]
    # Under a leaf there is nothing: a sibling is ../notes.
    with pytest.raises(Missing, match="no cell notes under c1"):
        await store.run(inside(nuspace.atomic(at("notes").id), plane="p", cell="c1"))
    # A plane's own run: Here names no cell, so . is the plane.
    assert await store.run(inside(nuspace.atomic(at("sub").id), plane="p")) == "q"
    with pytest.raises(LookupError):
        await store.read(at("notes").id)


# --- Cell: the handle -------------------------------------------------------------------------


def test_a_literal_cell_is_its_chain():
    c = Cell((ROOT, "p", "c1"))
    assert (c.id, c.node, c.container, c.entry) == ("c1", "c1", "p", ("p", "c1"))
    assert c.parent == Cell((ROOT, "p"))
    assert c.permalink == CellPath("~c1")
    root = Cell((ROOT,))
    assert (root.container, root.entry) == (None, None)
    with pytest.raises(ValueError, match="root has no parent"):
        _ = root.parent
    with pytest.raises(ValueError, match="starts at root"):
        Cell(("p", "c1"))
    assert pickle.loads(pickle.dumps(c)) == c  # noqa: S301
    assert Cell.of(ROOT) == root
    with pytest.raises(NotImplementedError):
        c.state(Counter)


async def test_a_cell_reads_its_name_and_path_and_follows_renames(space):
    store = space
    notes = Cell.of("c2")
    assert await store.read(nu.List.of(notes.name, notes.path)) == ["notes", "/team/notes"]
    assert await store.read(Cell((ROOT, "p", "c2")).path) == "/team/notes"
    assert await store.read(nu.List.of(Cell((ROOT,)).name, Cell((ROOT,)).path)) == ["", "/"]
    assert await store.read(nu.Str(at("/team/notes").permalink)) == "~c2"
    # Stored as ids, shown as a path: a rename updates what shows.
    await do(store, nuspace.cell.rename("p", "crew"))
    assert await store.read(notes.path) == "/crew/notes"
    # A move falls back to the id and its canonical path.
    await do(store, nuspace.cell.transfer("c2", "q"))
    assert await store.read(notes.path) == "/crew/sub/notes"


async def test_a_linked_cell_has_one_canonical_path_its_oldest_live_entry(space):
    store = space
    await do(store, nuspace.cell.link("c1", "q", name="again"))
    assert await store.read(Cell.of("c1").path) == "/team/summary"
    assert await store.read(Cell.of("c1", via="q").path) == "/team/sub/again"
    with pytest.raises(Missing, match="is not on plane"):
        await store.read(Cell.of("c2", via="q").path)
    await do(store, nuspace.cell.remove("c1"))
    assert await store.read(Cell.of("c1").path) == "/team/sub/again"


# --- Cost: bounded by depth, never by the space's size -----------------------------------


async def test_no_op_reads_more_as_the_space_grows(store, monkeypatch):
    """The same ops in a narrow plane and a wide one scan the same number of rows."""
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
        top = f"{tag}top"
        mid = f"{tag}mid"
        await do(
            store,
            nuspace.plane.add(ROOT, "s", id=top, name=top)
            >> nuspace.plane.add(top, "s", id=mid, name="mid")
            >> nu.Sequential(
                *(nuspace.cell.add(mid, "s", id=f"{tag}c{i}", name=f"c{i}") for i in range(width))
            ),
        )
        rows = []
        mine = f"{tag}c0"
        for term in (
            nuspace.cell.add(mid, "s", id=f"{tag}new", name="new"),
            nuspace.cell.rename(mine, "r"),
            nuspace.cell.move(mine, after=f"{tag}c1"),
            nuspace.cell.link(mine, top),
            nuspace.cell.remove(Cell.of(mine, via=top)),
            nuspace.cell.restore(Cell.of(mine, via=top)),
            nuspace.cell.set_meta(mine, {"x": 1}),
            nuspace.cell.exists(mine),
            at(f"/{top}/mid/r").id,
        ):
            scanned.clear()
            await store.run(nuspace.atomic(term))
            rows.append(len(scanned))
        return rows

    assert await cost(3, "n") == await cost(40, "w")


# --- State by scope ---------------------------------------------------------------------------


async def test_this_cell_and_plane_resolve_through_here(space):
    store = space
    mine = nuspace.here(Counter).value
    shared = at.plane.state(Counter).value
    step = mine.set(mine.fallback(0) + 1) >> shared.set(7)
    await store.run(inside(nuspace.atomic(step), plane="p", cell="c1"))
    await store.run(inside(nuspace.atomic(step), plane="p", cell="c1"))
    assert await store.read(State.cells.extract()) == {"c1": {"value": 2}}
    assert await store.read(State.planes.extract()) == {"p": {"value": 7}}
    # The same bound place, another cell.
    await store.run(inside(nuspace.atomic(step), plane="p", cell="c2"))
    assert await store.read(Counter.value.with_parent(State.cells["c2"])) == 1


async def test_by_id_and_by_path_land_where_with_parent_does(space):
    store = space
    await do(
        store,
        at.cell(id="c2").state(Counter).value.set(3)
        >> at.cell("/team/summary").state(Counter).value.set(4)
        >> at.plane("/team").state(Prefs).theme.set("dark")
        >> at.space.state(Prefs).theme.set("light"),
    )
    assert await store.read(Counter.value.with_parent(State.cells["c2"])) == 3
    assert await store.read(Counter.value.with_parent(State.cells["c1"])) == 4
    assert await store.read(Prefs.theme.with_parent(State.planes["p"])) == "dark"
    assert await store.read(Prefs.theme.with_parent(State.space)) == "light"
    assert await store.read(at.plane(id="p").state(Prefs).theme) == "dark"
    # A relative path from the running cell.
    sibling = at.cell("../notes").state(Counter).value
    assert await store.run(inside(nuspace.atomic(sibling), plane="p", cell="c1")) == 3


async def test_a_path_that_finds_nothing_raises_on_read_and_write(space):
    store = space
    gone = at.cell("/team/nobody").state(Counter).value
    with pytest.raises(Missing, match="no cell nobody"):
        await store.read(gone)
    # Where a name may be missing, the caller branches on the plane's name index first.
    held = nu.If(Space.indexes.by_name["p"].ids.get_item("nobody", "") == "", 0, gone)
    assert await store.read(held) == 0
    with pytest.raises(Missing):
        await do(store, gone.set(1))
    with pytest.raises(Missing):
        await do(store, at.plane("/nobody").content(NoteContent)["x"].body.set("x"))
    # A state slot never written reads NULL, as before.
    assert is_null(await store.read(at.cell(id="c3").state(Counter).value))


async def test_bare_places_raise_outside_a_cell_run(space):
    store = space
    for ref in (
        at.cell.state(Counter).value,
        at.plane.state(Counter).value,
        nuspace.here(Counter).value,
        at.cell("notes").state(Counter).value,
    ):
        with pytest.raises(LookupError):
            await store.read(ref)
    # The space has no "this": it works anywhere.
    assert is_null(await store.read(at.space.state(Prefs).theme))


async def test_content_is_a_dict_by_content_key_at_each_scope(space):
    store = space
    notes = at.cell("/team/summary").content(NoteContent)
    await do(
        store,
        notes["title"].body.set("hey")
        >> notes["todo"].body.set("water the basil")
        >> at.plane(id="p").content(NoteContent)["readme"].body.set("plane")
        >> at.space.content(NoteContent)["readme"].body.set("space"),
    )
    assert sorted(await store.read(nu.list(notes.keys()))) == ["title", "todo"]
    await do(store, notes["todo"].erase())
    assert await store.read(nu.list(notes.keys())) == ["title"]
    assert await store.read(State.content_cells.extract()) == {
        "testing.Note": {"cells": {"c1": {"entries": {"title": {"body": "hey"}}}}}
    }
    assert await store.read(at.space.content(NoteContent)["readme"].body) == "space"
    # This cell's content, through Here.
    own = at.cell.content(NoteContent)["title"].body
    assert await store.run(inside(nuspace.atomic(own), plane="p", cell="c1")) == "hey"


def test_at_takes_a_path_or_an_id_and_only_the_bare_scope_is_callable():
    with pytest.raises(TypeError, match="exactly one"):
        at.cell()
    with pytest.raises(TypeError, match="exactly one"):
        at.plane("/k", id="p")
    with pytest.raises(TypeError):
        at.cell("/a")("b")  # type: ignore[operator]
    with pytest.raises(TypeError):
        at.space("x")  # type: ignore[operator]
    with pytest.raises(ValueError, match="cell path"):
        at.cell("a//b")
    assert isinstance(at("/team"), Cell)
    assert isinstance(at.id("p"), Cell)


def test_a_place_is_built_once_and_travels_as_a_term():
    """Bound at module level, a place goes to a worker with the program, over the wire."""
    term = at.cell.state(Counter).value.set(1) >> at.cell("/team/summary").content(NoteContent)[
        "t"
    ].body.set("x")
    assert isinstance(wire.loads(wire.dumps(term)), nu.Nu)
    assert isinstance(wire.loads(wire.dumps(at("../x"))), Cell)


def test_inside_binds_the_ids_here_holds():
    read = nu.List.of(Here.plane, Here.cell, Here.plane_run, Here.cell_run)
    held = inside(read, plane="p", cell="c", plane_run="r", cell_run="cr")
    assert nu.run(held)[0] == ["p", "c", "r", "cr"]


async def test_a_path_place_inside_atomic_reads_space_from_a_snapshot(space):
    """One State commit: the path is read from Space, nothing is written there."""
    store = space
    await do(store, at.cell("/team/summary").state(Counter).value.set(1))
    term = nuspace.atomic(at.cell("/team/summary").state(Counter).value.set(2))
    assert isinstance(term, nustd.kv.RetryOnConflict)
    await store.run(term)
    assert await store.read(Counter.value.with_parent(State.cells["c1"])) == 2
