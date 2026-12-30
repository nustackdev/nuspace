"""Desks in a real browser: made by dropping, seen in all windows, with links, sizes and an order of their own."""

from __future__ import annotations

import re

import pytest
from opened import OpenedSpace
from person import Person
from playwright.async_api import expect

import nuspace
from nucell.cell import Cell, add
from nucell.store import ROOT


pytestmark = pytest.mark.timeout(120)


async def test_a_desk_is_made_by_dropping_and_is_in_all_windows(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    at = f"http://127.0.0.1:{space.port}"
    window, second = await browser.new_page(), await browser.new_page()
    here, there = Person(window), Person(second)
    ids = {}

    async def page(name, text, parent=ROOT):
        (ids[name],) = await space.run(nuspace.add("nuspace.page", parent))
        await space.run(Cell.from_id(ids[name]).set_name(name))
        await space.run(nuspace.add("nuspace.markdown", ids[name], text=text))

    async with space:
        await page("growth", "This is growth")
        await page("plan", "This is plan")
        await page("notes", "These are notes")
        await space.run(add(ROOT, "team"))
        await window.goto(f"{at}/c/growth")
        await second.goto(f"{at}/c/notes")
        await window.bring_to_front()
        await expect(here.viewer("growth").locator(".ProseMirror")).to_have_text("This is growth")
        await here.lists("Favorites", "Add or drop a page")

        # Beside one that shows by itself: a desk of the two, which this window goes to.
        await here.drag(here.row("plan"), here.viewer("growth"), 0.9, 0.5, "Open to the side")
        await here.shows("growth", "plan")
        await expect(window).to_have_url(re.compile(r"/d/\w{8}/\w{6}$"))
        await expect(window).to_have_title("plan · Untitled")
        await here.lists("Untitled", "Strip", ".growth", ".plan")
        await there.lists("Untitled", "Strip", ".growth", ".plan")
        # Below a pane, a Cell that is no Page.
        await here.drag(here.row("team"), here.viewer("plan"), 0.5, 0.9, "Place below")
        await here.shows("growth", "plan/team")
        await expect(here.viewer("team").locator("h1")).to_have_text("team")

        # Both Pages run, and each has its own text and caret.
        address = window.url
        for name, more in (("plan", ", more"), ("growth", ", as well")):
            editor = here.viewer(name).locator(".ProseMirror")
            await editor.click()
            await window.keyboard.press("End")
            await window.keyboard.type(more)
        await expect(here.viewer("plan").locator(".ProseMirror")).to_have_text("This is plan, more")
        await expect(window).to_have_title("growth · Untitled")
        await second.goto(address)
        text = there.viewer("growth").locator(".ProseMirror")
        await expect(text).to_have_text("This is growth, as well")
        await window.bring_to_front()

        # A pane moves by its header, and its Page goes on.
        node = await here.viewer("growth").locator(".ProseMirror").element_handle()
        header = here.viewer("team").locator("header")
        await here.drag(header, here.viewer("growth"), 0.9, 0.5, "New column")
        await here.shows("growth", "team", "plan")
        await there.shows("growth", "team", "plan")
        assert await node.evaluate("one => one.isConnected")

        # In the middle of the stage it shows by itself, and Back is on the desk again.
        await here.drag(here.row("notes"), window.get_by_role("main"), 0.5, 0.52, "Open in full")
        await expect(window).to_have_url(f"{at}/c/notes")
        await window.go_back()
        await expect(window).to_have_url(address)
        await here.shows("growth", "team", "plan")

        # On another desk it moves there, by its row or its header, and to its end or between.
        team = here.viewer("team").locator("header")
        await here.drag(team, here.desk("Favorites").get_by_text("Favorites"), says="Move here")
        await here.lists("Favorites", "team")
        await there.shows("growth", "plan")
        await here.drag(
            here.row("plan", "Untitled"), here.row("team", "Favorites"), 0.5, 0.1, "Move here"
        )
        await here.lists("Favorites", "plan", "team")
        # One pane is left of the strip.
        await here.lists("Untitled", "growth")
        await here.drag(here.row("notes"), here.row("plan", "Favorites"), 0.9, 0.95, "Pin")
        await here.lists("Favorites", "plan", "notes", "team")
        # Once on a desk, and no more.
        plan = here.row("plan", "Favorites")
        await here.drag(here.row("plan"), plan, 0.5, 0.5, "Already in this desk")
        await there.lists("Favorites", "plan", "notes", "team")
        await here.drag(here.row("team", "Favorites"), plan, 0.9, 0.5, "Open to the side")
        await there.lists("Favorites", "Strip", ".plan", ".team", "notes")

        # Deleted in one window, the other goes on to what it showed before, and Undo has it back.
        await expect(second).to_have_url(address)
        await here.desk("Untitled").get_by_text("Untitled").hover()
        await here.desk("Untitled").get_by_label("Delete Untitled").click()
        await expect(there.desk("Untitled")).to_have_count(0)
        await expect(second).to_have_url(f"{at}/c/notes")
        await expect(window).to_have_url(f"{at}/c/notes")
        await window.get_by_role("button", name="Undo").click()
        await there.lists("Untitled", "growth")

    async with space:
        await window.reload()
        await here.lists("Favorites", "Strip", ".plan", ".team", "notes")
        await here.lists("Untitled", "growth")
    assert "could not do it" not in space.said.read_text()


async def test_a_pane_follows_links_and_keeps_its_size(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    at = f"http://127.0.0.1:{space.port}"
    window = await browser.new_page()
    here = Person(window)
    main = window.get_by_role("main")

    async with space:
        (growth,) = await space.run(nuspace.add("nuspace.page", ROOT))
        await space.run(Cell.from_id(growth).set_name("growth"))
        (release,) = await space.run(nuspace.add("nuspace.page", growth))
        await space.run(Cell.from_id(release).set_name("release"))
        await space.run(nuspace.add("nuspace.markdown", release, text="1.0"))
        (plan,) = await space.run(nuspace.add("nuspace.page", ROOT))
        await space.run(Cell.from_id(plan).set_name("plan"))
        await window.goto(f"{at}/c/growth/release")

        await here.lists("Favorites", "Add or drop a page")
        await expect(here.viewer("release").locator(".ProseMirror")).to_have_text("1.0")

        # A new desk by its row, a name, and a Page by the menu.
        await window.get_by_role("treeitem", name="New desk").click()
        await expect(main).to_contain_text("This desk is empty")
        await here.desk("Untitled").get_by_text("Untitled").hover()
        await here.desk("Untitled").get_by_label("Rename Untitled").click()
        await window.keyboard.type("Work")
        await window.keyboard.press("Enter")
        await expect(window).to_have_title("Work")
        for name in ("release", "plan"):
            await here.row(name).click(button="right")
            await window.get_by_role("menuitem", name="Open to the side").click()
        await here.shows("release", "plan")
        await here.lists("Work", "Strip", ".release", ".plan")

        # A link in a pane shows in its place, and the desk knows what was there.
        address = window.url
        await here.viewer("release").get_by_role("link", name="growth").click()
        await here.shows("growth", "plan")
        await expect(window).to_have_url(address)
        await here.lists("Work", "Strip", "./\ngrowth", ".plan")
        await window.reload()
        await here.shows("growth", "plan")
        await here.desk("Work").get_by_label("Reset to release", exact=True).first.click()
        await here.shows("release", "plan")
        await here.viewer("release").get_by_role("link", name="growth").click()
        await here.row("growth", "Work").hover()
        await here.desk("Work").get_by_label("Keep growth").click()
        await here.lists("Work", "Strip", ".growth", ".plan")

        # A column has the width it is dragged to, and a pane its part of the height.
        column = main.locator("[data-column]").first
        box = await column.bounding_box()
        edge = box["x"] + box["width"], box["y"] + 300
        await window.mouse.move(*edge)
        await window.mouse.down()
        await window.mouse.move(edge[0] - 150, edge[1], steps=5)
        await window.mouse.up()
        await here.drag(here.row("web"), here.viewer("growth"), 0.5, 0.9, "Place below")
        await here.shows("growth/web", "plan")
        box = await here.viewer("growth").bounding_box()
        edge = box["x"] + 100, box["y"] + box["height"]
        await window.mouse.move(*edge)
        await window.mouse.down()
        await window.mouse.move(edge[0], edge[1] - 150, steps=5)
        await window.mouse.up()
        sizes = "all => all.map(v => [v.offsetWidth, v.offsetHeight])"
        before = await main.locator("[data-viewer]").evaluate_all(sizes)
        assert before[0][0] < before[2][0]
        assert before[0][1] + 290 < before[1][1]
        await window.wait_for_timeout(300)
        await window.reload()
        await here.shows("growth/web", "plan")
        assert await main.locator("[data-viewer]").evaluate_all(sizes) == before

        # Desks in another order, by their titles.
        titles = window.locator("aside:visible section[aria-label]")
        favorites = here.desk("Favorites").get_by_text("Favorites")
        await here.drag(here.desk("Work").get_by_text("Work"), favorites, 0.5, 0.2)
        await expect(titles.nth(1)).to_have_attribute("aria-label", "Work")

        # Taken out of the space, it says so where it was, and can be closed there.
        await space.run(Cell.from_id(plan).detach())
        missing = main.locator("[data-viewer]").last
        await expect(missing).to_contain_text("Nothing is at this address")
        await missing.get_by_role("button", name="Close").last.click()
        await here.shows("growth/web")
        await here.lists("Work", "Strip", ".Column", "..growth", "..web")
        # Closed by its header, the desk is there still.
        await main.get_by_label("Close Work").click()
        await expect(window).to_have_url(f"{at}/c/growth/release")
        await here.lists("Work", "Strip", ".Column", "..growth", "..web")
    assert "could not do it" not in space.said.read_text()
