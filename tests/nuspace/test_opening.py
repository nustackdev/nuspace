"""The open list: what a window says it shows is open, whatever it is, and only what differs is touched."""

from __future__ import annotations

import pytest
import pytest_asyncio
from opened import OpenedSpace
from window import VIEWERS, Window, until

import nu
import nuspace
import nustd.kv as kv
from nucell.cell import Cell, add
from nucell.run import Runs
from nucell.store import ROOT
from nucell_std.state import state
from nuspace.page.params import Opened


pytestmark = pytest.mark.timeout(60)

CELLS = ("cells",)


@pytest_asyncio.fixture
async def space(tmp_path):
    async with OpenedSpace(tmp_path / "it") as space:
        yield space
    said = space.said.read_text()
    assert "failed" not in said
    assert "could not" not in said


async def pages(space, count):
    """The ids of new Pages."""
    return [(await space.run(nuspace.add("nuspace.page", ROOT)))[0] for _ in range(count)]


async def plain(space, name):
    """The id of a new Cell that is no Page."""
    await space.run(add(ROOT, name))
    return await space.run(nu.Str(Cell.from_path(f"/{name}")))


def places(window):
    """The path of the place of each Cell that has drawn there, by its id."""
    pages = {
        node["cell"]: at
        for at, node in window.tree.items()
        if at[:-1] == ("pages",) and "arrangement.rows" in node and "cell" in node
    }
    cells = {at[-1]: at for at, node in window.tree.items() if at[:-1] == CELLS and "name" in node}
    return pages | cells


async def places_of(window, *cells):
    """The same, once these have one and no others."""
    await until(lambda: places(window).keys() == set(cells), f"places for {cells}")
    return places(window)


async def runs(space, page):
    return await space.run(Runs.by_cell(page).count())


async def ran_only(space, page):
    """Nothing of ``page`` ran but what shows it."""
    assert await runs(space, page) == 1


def missing(window):
    return window.tree[VIEWERS]["missing"]


async def test_all_of_a_list_is_open_and_another_list_touches_what_differs(space):
    first, second, third = await pages(space, 3)
    folder = await plain(space, "folder")
    async with Window(space.port) as window:
        await places_of(window, first)
        await window.opens(first, folder, second)
        before = await places_of(window, first, folder, second)

        # The same in another order, then with other params, then one more and one less.
        await window.opens(second, first, folder)
        await window.opens(second, (first, {"team": "a"}), folder)
        kept = state(Opened, Cell.from_path("/web/tabs/testing1"))
        while await space.run(kv.atomic(kept.pages[first])) != {"team": "a"}:
            pass
        assert places(window) == before
        await window.opens((first, {"team": "a"}), third, folder)
        after = await places_of(window, first, third, folder)
        assert after[first] == before[first]
        for page in (first, second, third):
            await ran_only(space, page)
        await window.opens()
        await places_of(window)


async def test_of_two_lists_at_once_the_last_one_counts(space):
    first, second, third = await pages(space, 3)
    async with Window(space.port) as window:
        await places_of(window, first)
        for page in (second, third, second, third):
            await window.opens(page)
        await places_of(window, third)
        await window.go("/c/page-2")
        await window.go("/c/page")
        await places_of(window, first)


async def test_nothing_runs_that_the_first_list_closes(space):
    first, second = await pages(space, 2)
    async with Window(space.port) as window:
        await places_of(window, first)
    async with Window(space.port, address=f"/id/{second}") as window:
        await places_of(window, second)
        await ran_only(space, first)


async def test_what_is_not_in_the_space_is_missing_until_it_comes_back(space):
    first, second = await pages(space, 2)
    async with Window(space.port) as window:
        await window.opens(first, (second, {"team": "a"}), "nope")
        await places_of(window, first, second)
        await until(lambda: missing(window) == ["nope"])
        await space.run(Cell.from_id(second).detach())
        await until(lambda: missing(window) == [second, "nope"])
        before = await places_of(window, first)
        await space.run(Cell.from_id(ROOT).append(second))
        await until(lambda: missing(window) == ["nope"])
        assert (await places_of(window, first, second))[first] == before[first]
        await ran_only(space, first)


async def test_one_turns_into_a_page_and_back_while_it_is_open(space):
    first, page = await pages(space, 2)
    async with Window(space.port) as window:
        await window.opens(first, (page, {"team": "a"}))
        before = await places_of(window, first, page)
        await space.run(Cell.from_id(page).remove_class("page"))
        await until(lambda: places(window).get(page) == (*CELLS, page))
        await space.run(Cell.from_id(page).add_class("page"))
        await until(lambda: places(window).get(page, CELLS)[0] == "pages")
        # With what it was opened with, and the one beside it goes on.
        kept = state(Opened, Cell.from_path("/web/tabs/testing1"))
        assert await space.run(kv.atomic(kept.pages[page])) == {"team": "a"}
        assert places(window)[first] == before[first]
        await ran_only(space, first)
