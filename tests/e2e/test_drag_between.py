"""One drag for all: between the tree, the desks in the sidebar, the stage, its panes and the tray."""

from __future__ import annotations

import re

import pytest
from opened import OpenedSpace
from person import Person
from playwright.async_api import expect

import nuspace
from nucell.cell import Cell, add
from nucell.run import Runs
from nucell.store import ROOT


pytestmark = pytest.mark.timeout(240)


async def _page(space, name):
    (id,) = await space.run(nuspace.add("nuspace.page", ROOT))
    await space.run(Cell.from_id(id).set_name(name))
    await space.run(nuspace.add("nuspace.markdown", id, text=f"This is {name}"))
    return id


async def test_a_page_dragged_from_the_tray_to_a_desk_keeps_its_run(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    window = await browser.new_page()
    here = Person(window)

    async with space:
        for name in ("growth", "notes"):
            await _page(space, name)
        plan = await _page(space, "plan")

        async def going():
            """The ids of its Runs that go on, and of all."""
            runs = Runs.by_cell(plan)
            return (
                await space.run(runs.filter(lambda run: run.state == "going").count()),
                await space.run(runs.count()),
            )

        await window.goto(f"http://127.0.0.1:{space.port}/c/growth")
        await here.drag(here.row("notes"), here.viewer("growth"), 0.9, 0.5, "Open to the side")
        await here.shows("growth", "notes")
        await here.drag(here.row("plan"), here.bar, says="Open in tray")
        text = here.small("plan").locator(".ProseMirror")
        await expect(text).to_have_text("This is plan")
        await text.click()
        await window.keyboard.press("End")
        await window.keyboard.type(" now")
        assert await going() == (1, 1)

        # Onto the desk, where it is still what it was.
        await here.drag(here.item("plan"), here.viewer("notes"), 0.1, 0.4, "New column")
        await here.shows("growth", "plan", "notes")
        await expect(here.bar).to_be_hidden()
        await expect(here.viewer("plan").locator(".ProseMirror")).to_have_text("This is plan now")
        assert await going() == (1, 1)

        # And back, by its header, and to the desk again by the menu.
        await here.drag(here.header("plan"), here.bar, says="Open in tray")
        await here.shows("growth", "notes")
        await expect(text).to_have_text("This is plan now")
        await here.pick(here.item("plan"), "Open to the side")
        await here.shows("growth", "plan", "notes")
        await window.wait_for_timeout(500)
        assert await going() == (1, 1)
    assert "failed" not in space.said.read_text()


async def test_everything_is_dragged_to_everywhere(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    at = f"http://127.0.0.1:{space.port}"
    window = await browser.new_page()
    here = Person(window)
    title = here.desk("Favorites").get_by_text("Favorites", exact=True)

    async with space:
        for name in ("growth", "plan", "notes"):
            await _page(space, name)
        await space.run(add(ROOT, "team"))
        await window.goto(f"{at}/c/plan")
        await expect(here.viewer("plan").locator(".ProseMirror")).to_have_text("This is plan")
        await here.lists("Favorites", "Add or drop a page")

        # What shows by itself, by its header: to a desk, where the window goes too.
        await here.drag(here.header("plan"), title, says="Move here")
        await here.lists("Favorites", "plan")
        await expect(window).to_have_url(re.compile(r"/d/favorite/\w+$"))

        # The Cell alone on it to the tray, which leaves the desk empty, and back from there.
        await here.drag(here.header("plan"), here.bar, says="Open in tray")
        await here.lists("Favorites", "Add or drop a page")
        await expect(here.stage).to_contain_text("This desk is empty")
        await here.drag(here.item("plan"), here.stage, 0.3, 0.3, "Move here")
        await here.lists("Favorites", "plan")
        await expect(here.bar).to_be_hidden()

        # From the tray beside it, and a pane onto a window of the tray.
        await here.drag(here.row("team"), here.bar, says="Open in tray")
        await here.drag(here.item("team"), here.viewer("plan"), 0.1, 0.4, "Open to the side")
        await here.shows("team", "plan")
        await here.drag(here.row("notes"), here.bar, says="Open in tray")
        await here.drag(here.header("team"), here.small("notes"), says="Replace")
        await expect(here.items).to_have_text(["team"])
        await here.lists("Favorites", "plan")

        # From the tray to a new desk, by the row that makes one, and in full, in the middle.
        await here.item("team").click()
        await expect(here.open).to_have_count(0)
        new = window.get_by_role("treeitem", name="New desk")
        box = await new.bounding_box()
        await window.mouse.move(*_middle(await here.item("team").bounding_box()))
        await window.mouse.down()
        await window.mouse.move(*_middle(box), steps=8)
        await window.mouse.move(_middle(box)[0] + 1, _middle(box)[1])
        await window.mouse.up()
        await here.lists("Untitled", "team")
        await expect(here.viewer("team")).to_be_visible()
        await here.drag(here.row("notes"), here.bar, says="Open in tray")
        await here.item("notes").click()
        await expect(here.open).to_have_count(0)
        await here.drag(here.item("notes"), here.stage, 0.5, 0.52, "Open in full")
        await expect(window).to_have_url(f"{at}/c/notes")
        await expect(here.bar).to_be_hidden()
        await here.lists("Untitled", "team")

        # Beside one that shows by itself, from the tray: a desk of the two.
        await here.drag(here.row("growth"), here.bar, says="Open in tray")
        await here.drag(here.item("growth"), here.viewer("notes"), 0.1, 0.4, "Open to the side")
        await here.shows("growth", "notes")
        await expect(here.bar).to_be_hidden()

        # A row of a desk that doesn't show, which keeps it, and one of the desk that does.
        await here.drag(here.row("plan", "Favorites"), here.bar, says="Open in tray")
        await here.lists("Favorites", "plan")
        await here.drag(here.item("plan"), title, says="Already in this desk")
        await expect(here.items).to_have_text(["plan"])

        # A whole strip is no one Cell.
        strip = window.locator("aside:visible").get_by_role("treeitem").filter(has_text="Strip")
        await here.drag(strip, here.small("plan"), says="A strip can't go to the tray")
        await here.drag(strip, here.row("team"), says="Can't move a strip in here")
        await here.drag(strip, here.stage, 0.5, 0.52, "A strip can't open in full")
        await here.shows("growth", "notes")

        # Into the tree, where each moves in the space, and stays on the screen as it is.
        await here.drag(here.header("notes"), here.row("team"), says="Move inside")
        await here.lists("Space", "sys", "web", "growth", "plan", "team", ".notes")
        await here.drag(here.item("plan"), here.row("growth"), says="Move inside")
        await here.lists("Space", "sys", "web", "growth", ".markdown", ".plan", "team", ".notes")
        await here.drag(here.row("team", "Untitled"), here.row("growth"), says="Move inside")
        await here.lists("Space", "sys", "web", "growth", ".markdown", ".plan", ".team", "..notes")
        await here.shows("growth", "notes")
        await expect(here.items).to_have_text(["plan"])
    assert "could not do it" not in space.said.read_text()


def _middle(box):
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
