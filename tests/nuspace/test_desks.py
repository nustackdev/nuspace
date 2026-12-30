"""Desks on the wire: two windows that change them, what is refused, and Favorites."""

from __future__ import annotations

import pytest
from opened import OpenedSpace
from window import Window, until

import nu
import nustd.kv as kv
from nucell.cell import Cell, add
from nucell.store import ROOT
from nucell_std.state import state
from nuspace.web.desks import Desks
from nuspace.web.items import cells_of, entries
from nuspace.web.items import items as listed


pytestmark = pytest.mark.timeout(60)

DESKS, CELLS = ("desks",), ("cells",)


def link(cell, **params):
    return {"cell": cell, "params": params}


def one(cell, **more):
    return {"kind": "cell", "original": link(cell), **more}


def strip(*columns):
    """Of columns that are lists of Cells."""
    panes = [
        [{"share": 1 / len(cells), "original": link(cell)} for cell in cells] for cells in columns
    ]
    return {"kind": "strip", "columns": [{"panes": held} for held in panes]}


def items(window, desk):
    """The ids of what is on a desk, ``None`` for no desk."""
    held = window.tree.get(DESKS, {}).get(f"desk/{desk}")
    return held and [item["id"] for item in held["items"]]


def order(window):
    return window.tree.get(DESKS, {}).get("order")


def write(desk, order, sets=(), deletes=()):
    return {"desk": desk, "sets": dict(sets), "deletes": list(deletes), "order": list(order)}


async def test_a_desk_changes_in_all_windows(tmp_path):
    async with OpenedSpace(tmp_path / "it") as space:
        await space.run(add(ROOT, "team"))
        team = await space.run(nu.Str(Cell.from_path("/team")))
        async with Window(space.port) as window, Window(space.port, "testing2") as other:

            async def shows(said, value):
                for each in (window, other):
                    await until(lambda each=each: said(each) == value, value)

            await shows(order, ["favorite"])
            await shows(lambda each: items(each, "favorite"), [])
            assert window.tree[DESKS]["desk/favorite"] == {"name": "Favorites", "items": []}

            both = [{"id": "a", **one(team)}, {"id": "b", **strip(["x"], ["y", "z"])}]
            await window.says(DESKS, "desk.create", desk="d1", name="Work", items=both)
            await shows(order, ["favorite", "d1"])
            await shows(lambda each: items(each, "d1"), ["a", "b"])
            assert other.tree[DESKS]["desk/d1"] == {"name": "Work", "items": both}
            # Folded away in the tree or not, it says how a Cell on a desk looks, or that it is gone.
            await until(lambda: other.tree[CELLS].get(f"cell/{team}", {}).get("name") == "team")
            await until(lambda: other.tree[CELLS].get("cell/x", 0) is None)
            await space.run(Cell.from_id(team).detach())
            await until(lambda: other.tree[CELLS][f"cell/{team}"] is None)
            await space.run(Cell.from_id(ROOT).append(team))
            await until(lambda: (other.tree[CELLS][f"cell/{team}"] or {}).get("name") == "team")

            # From one to another, and in another order, all in one.
            await other.says(
                DESKS,
                "items.write",
                writes=[
                    write("d1", ["c", "b"], {"c": one("q")}, ["a", "nope"]),
                    write("favorite", ["a"], {"a": one(team, recent=link("w", tab="1"))}),
                ],
            )
            await shows(lambda each: items(each, "d1"), ["c", "b"])
            await shows(lambda each: items(each, "favorite"), ["a"])
            await window.says(DESKS, "desk.rename", desk="d1", name="Home")
            await shows(lambda each: each.tree[DESKS]["desk/d1"]["name"], "Home")
            await window.says(DESKS, "desk.move", desk="d1", before="favorite")
            await shows(order, ["d1", "favorite"])
            await window.says(DESKS, "desk.move", desk="d1", before="")
            await shows(order, ["favorite", "d1"])

            await window.says(DESKS, "desk.delete", desk="d1")
            await shows(order, ["favorite"])
            await shows(lambda each: items(each, "d1"), None)
            # What comes at once is done in turn: each is about what the one before made.
            await window.says(DESKS, "desk.create", desk="d2", name="Work", items=[])
            await window.says(DESKS, "desk.move", desk="d2", before="favorite")
            added = [write("d2", ["a"], {"a": one(team)})]
            await window.says(DESKS, "items.write", writes=added)
            await shows(order, ["d2", "favorite"])
            await shows(lambda each: items(each, "d2"), ["a"])
        assert "could not do it" not in space.said.read_text()


async def test_what_is_refused_changes_nothing_and_the_window_is_told(tmp_path):
    async with OpenedSpace(tmp_path / "it") as space, Window(space.port) as window:
        await until(lambda: order(window) == ["favorite"])
        await window.says(DESKS, "items.write", writes=[write("favorite", ["a"], {"a": one("q")})])
        await until(lambda: items(window, "favorite") == ["a"])

        async def told(event, **fields):
            """It says again how the desks are."""
            window.tree[DESKS].clear()
            await window.says(DESKS, event, **fields)
            await until(lambda: order(window) == ["favorite"])
            assert items(window, "favorite") == ["a"]

        wrong = {"b": strip(["x"], ["x"])}
        # The first of the two is right, and isn't written either.
        await told(
            "items.write",
            writes=[write("favorite", ["a", "c"], {"c": one("q")}), write("favorite", [], wrong)],
        )
        gone = [write("favorite", [], deletes=["a"]), write("gone", ["a"], {"a": one("q")})]
        await told("items.write", writes=gone)
        await told("desk.create", desk="favorite", name="Again", items=[])
        await told("desk.rename", desk="gone", name="x")


async def test_favorites_comes_once_and_to_a_space_that_has_none(tmp_path):
    space = OpenedSpace(tmp_path / "it")

    async def has(window, *desks):
        # It asks where / leads too, and leaves only once it knows.
        await until(lambda: window.commands and order(window) == list(desks))

    async with space, Window(space.port) as window:
        await has(window, "favorite")
        await window.says(DESKS, "desk.delete", desk="favorite")
        await has(window)
    async with space, Window(space.port) as window:
        await has(window)
    # As one from before there were desks.
    await space.run(kv.atomic(state(Desks, Cell.from_path("/web")).desks.erase()))
    async with space, Window(space.port) as window:
        await has(window, "favorite")


@pytest.mark.parametrize(
    "wrong",
    [
        "text",
        {"a": one("")},
        {"": one("x")},
        {"a": {**one("x"), "id": "a"}},
        {"a": {**one("x"), "kind": "strip"}},
        {"a": {**one("x"), "recent": None}},
        {"a": {"kind": "cell", "original": {"cell": "x", "params": {"nr": 1}}}},
        {"a": strip()},
        {"a": strip(["x"])},
        {"a": strip(["x"], [])},
        {"a": strip(["x", "y"], ["x"])},
        {"a": {"kind": "strip", "columns": [{**strip(["x", "y"])["columns"][0], "width": 0}]}},
        {
            "a": {
                "kind": "strip",
                "columns": [{"panes": [{"share": 0.4, "original": link("x")}] * 2}],
            }
        },
    ],
)
def test_no_items(wrong):
    with pytest.raises(ValueError, match="item"):
        entries(wrong)


def test_items_and_the_cells_in_them():
    held = {"a": one("x", recent=link("y", tab="1")), "b": strip(["y", "z"])}
    assert entries(held) == held
    assert entries([{"id": id, **item} for id, item in held.items()]) == held
    assert cells_of({"d": {"entries": held}, "e": {"name": "None"}}) == ["x", "y", "z"]
    assert cells_of(None) == []
    assert listed({**held, "c": {"kind": "none"}}) == [{"id": id, **held[id]} for id in held]
