"""The tray: Cells in windows over the stage, in and out by menu and link, the same in all windows."""

from __future__ import annotations

import pytest
from opened import OpenedSpace
from playwright.async_api import expect

import nuspace
from nucell.cell import Cell, add
from nucell.run import Runs
from nucell.store import ROOT


pytestmark = pytest.mark.timeout(180)


class Tray:
    """What a person sees and does in one window."""

    def __init__(self, window):
        self.window = window
        self.stage = window.get_by_role("main")
        self.bar = window.get_by_role("toolbar", name="Tray")
        self.items = self.bar.locator("[data-slot=tray-item-button]")
        self.open = window.locator("[data-slot=tray][data-state=open]")

    def row(self, name):
        text = self.window.get_by_text(name, exact=True)
        return self.window.locator("[role=treeitem][aria-level]:visible").filter(has=text)

    def item(self, name):
        return self.bar.get_by_role("button", name=name, exact=True)

    def shows(self, name):
        """The window of a Cell, open."""
        return self.window.get_by_role("dialog", name=name, exact=True)

    async def pick(self, on, what):
        await on.click(button="right")
        await self.window.get_by_role("menuitem", name=what, exact=True).click()

    async def layout(self, mode):
        await self.bar.get_by_role("button", name="Layout").click()
        await self.window.get_by_role("menuitemradio", name=mode).click()


@pytest.fixture
def space(tmp_path):
    return OpenedSpace(tmp_path / "it")


async def _pages(space, *names):
    ids = []
    for name in names:
        (id,) = await space.run(nuspace.add("nuspace.page", ROOT))
        await space.run(Cell.from_id(id).set_name(name))
        text = f"This is {name}"
        await space.run(nuspace.add("nuspace.markdown", id, text=text))
        ids.append(id)
    return ids


async def test_cells_go_to_the_tray_and_back(space, browser):
    at = f"http://127.0.0.1:{space.port}"
    window, other = await browser.new_page(), await browser.new_page()
    tray, there = Tray(window), Tray(other)
    stage, bar = tray.stage, tray.bar

    async with space:
        _, plan, _ = await _pages(space, "growth", "plan", "notes")
        await space.run(add(ROOT, "team"))
        await window.goto(f"{at}/c/plan?by=me")
        text = stage.locator(".ProseMirror")
        await expect(text).to_have_text("This is plan")
        await expect(bar).to_be_hidden()

        # Off the stage, which goes home. Its Page goes on, and so does what was typed.
        await text.click()
        await window.keyboard.press("End")
        await window.keyboard.type(" now")
        await tray.pick(stage.locator("header"), "Open in tray")
        await expect(window).to_have_url(f"{at}/c/growth")
        await expect(text).to_have_text("This is growth")
        shown = tray.shows("plan").locator(".ProseMirror")
        await expect(shown).to_have_text("This is plan now")
        assert await space.run(Runs.by_cell(plan).count()) == 1

        # Any Cell, from its row, and then home stays, as there is nowhere to go.
        await tray.pick(tray.row("team"), "Open in tray")
        await expect(tray.shows("team").get_by_role("heading", level=1)).to_have_text("team")
        await stage.locator("header").click(button="right")
        await expect(window.get_by_role("menuitem", name="Copy link")).to_be_visible()
        await expect(window.get_by_role("menuitem", name="Open in tray")).to_have_count(0)
        await window.keyboard.press("Escape")

        # The other window has the same tray, and what one does the other shows.
        await other.goto(f"{at}/c/notes")
        await expect(there.items).to_have_text(["plan", "team"])
        await expect(there.shows("plan").locator(".ProseMirror")).to_have_text("This is plan now")
        await other.bring_to_front()
        await there.item("plan").click()
        await expect(there.open).to_have_count(1)
        await window.bring_to_front()
        await expect(tray.open).to_have_count(1)
        # Minimized it runs in neither.
        going = Runs.by_cell(plan).filter(lambda run: run.state == "going")
        for _ in range(200):
            if not await space.run(going.count()):
                break
            await window.wait_for_timeout(50)
        assert await space.run(going.count()) == 0

        # After a reload it is as it was, and a minimized one has its name.
        await window.reload()
        await expect(tray.items).to_have_text(["plan", "team"])
        await expect(tray.open).to_have_count(1)
        await tray.item("plan").click()
        await expect(shown).to_have_text("This is plan now")

        # The same in the other modes, and out by the menu, with its params.
        for mode in ("To side", "Free"):
            await tray.layout(mode)
            await expect(shown).to_have_text("This is plan now")
        await tray.pick(tray.shows("plan").get_by_text("plan", exact=True), "Open in full")
        await expect(window).to_have_url(f"{at}/c/plan?by=me")
        await expect(text).to_have_text("This is plan now")
        await expect(tray.items).to_have_count(1)
        await expect(there.items).to_have_count(1)

        # Taken out of the space it says so, and closes only by hand.
        await space.run(Cell.from_path("/team").detach())
        await tray.layout("To bottom")
        if not await tray.open.count():
            await tray.items.click()
        await expect(tray.open.get_by_text("Nothing is at this address")).to_be_visible()
        await tray.open.get_by_role("button", name="Close").last.click()
        await expect(bar).to_be_hidden()
    assert "failed" not in space.said.read_text()


async def test_the_page_keeps_clear_of_the_tray(space, browser):
    window = await browser.new_page()
    tray = Tray(window)
    text = tray.stage.locator("[data-block]")

    async with space:
        await _pages(space, "growth", "plan")
        await window.goto(f"http://127.0.0.1:{space.port}/c/growth")
        await expect(text.locator(".ProseMirror")).to_have_text("This is growth")
        before = await text.bounding_box()
        await tray.pick(tray.row("plan"), "Open in tray")
        await expect(tray.open).to_be_visible()
        end = "getComputedStyle(document.querySelector('main section [class*=pt-doc-pad]')).paddingBottom"
        assert float((await window.evaluate(end))[:-2]) > 200
        await tray.layout("To side")
        panel = await tray.open.bounding_box()
        after = await text.bounding_box()
        assert after["x"] < before["x"]
        assert after["x"] + after["width"] <= panel["x"]
        await tray.open.get_by_role("button", name="Close").click()
        await expect(tray.open).to_have_count(0)
        assert await text.bounding_box() == before
