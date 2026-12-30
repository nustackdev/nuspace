"""The sidebar: unfolding, walking it with the keys, the rail, a narrow window, and what others change."""

from __future__ import annotations

import re

import pytest
from opened import OpenedSpace
from playwright.async_api import expect

import nuspace
from nucell.cell import Cell
from nucell.store import ROOT


pytestmark = pytest.mark.timeout(120)


async def test_the_sidebar_by_mouse_by_keys_and_as_others_change_it(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    at = f"http://127.0.0.1:{space.port}"
    window = await browser.new_page()
    keys = window.keyboard
    # Of the Pages alone.
    other = re.compile(r"^(sys|web|markdown)$")
    rows = window.locator("[data-row-cell]:visible").filter(has_not_text=other)

    async def page(name, parent=ROOT):
        (id,) = await space.run(nuspace.add("nuspace.page", parent))
        await space.run(Cell.from_id(id).set_name(name))
        # So it opens without taking the keyboard, as an empty one does.
        await space.run(nuspace.add("nuspace.markdown", id, text=f"This is {name}"))
        return id

    def row(name):
        return rows.filter(has=window.get_by_text(name, exact=True))

    async def shows(*names):
        await expect(rows).to_have_text(list(names))

    async def is_at(name, path):
        await expect(rows.and_(window.locator("[aria-selected=true]"))).to_have_text(name)
        await expect(window).to_have_url(f"{at}/c/{path}")
        await expect(window.locator(".ProseMirror:visible")).to_have_text(f"This is {name}")

    async with space:
        growth = await page("growth")
        release = await page("release", growth)
        await page("notes", release)
        await page("team", growth)
        plan = await page("plan")

        # A deep address opens the branches above its Page, and nothing else.
        await window.goto(f"{at}/c/growth/release/notes")
        await is_at("notes", "growth/release/notes")
        await shows("growth", "release", "notes", "team", "plan")

        # By the keys: up to the Block over it, step out, fold, step out, fold, down, open, unfold.
        text = window.get_by_role("treeitem", name="markdown")
        await row("notes").focus()
        for key in ("ArrowUp", "ArrowLeft", "ArrowLeft", "ArrowLeft", "ArrowLeft"):
            await keys.press(key)
        await shows("growth", "plan")
        await expect(row("growth")).to_be_focused()
        await keys.press("ArrowDown")
        await keys.press("Enter")
        await is_at("plan", "plan")
        await keys.press("ArrowUp")
        await keys.press("ArrowDown")
        await expect(text).to_have_count(0)
        await keys.press("ArrowRight")
        await expect(text).to_be_visible()

        # What is folded stays folded, and what isn't stays open.
        await window.reload()
        await is_at("plan", "plan")
        await shows("growth", "plan")
        await expect(text).to_be_visible()
        await row("growth").hover()
        await row("growth").get_by_label("Expand").click()
        await shows("growth", "release", "team", "plan")

        # What others change shows at once.
        await space.run(Cell.from_id(release).set_name("launch"))
        await shows("growth", "launch", "team", "plan")
        await space.run(Cell.from_id(plan).append(release))
        await shows("growth", "team", "plan", "launch")
        await space.run(Cell.from_id(release).detach())
        await shows("growth", "team", "plan")

        # A new Page inside the one whose row has the keyboard.
        await row("team").focus()
        await keys.press("Control+Alt+Shift+N")
        await keys.type("empty")
        await keys.press("Enter")
        await expect(window).to_have_url(f"{at}/c/growth/team/page")
        await shows("growth", "team", "page", "plan")

        # Folded to the rail, which has the desks and the Pages at the top.
        rail = window.locator("aside:visible").get_by_role("link")
        await keys.press("Control+Backslash")
        await expect(rows).to_have_count(0)
        await expect(rail).to_have_count(3)
        await rail.last.click()
        await expect(window).to_have_url(f"{at}/c/plan")
        await keys.press("Control+Backslash")
        await is_at("plan", "plan")

        # A narrow window has the rail, and the sidebar over the Page when asked for.
        await window.set_viewport_size({"width": 420, "height": 700})
        await expect(rows).to_have_count(0)
        await keys.press("Control+Backslash")
        await shows("growth", "team", "page", "plan")
        await keys.press("Escape")
        await expect(rows).to_have_count(0)
        await window.get_by_label("Show sidebar").click()
        await row("team").click()
        await expect(rows).to_have_count(0)
        await expect(window).to_have_url(f"{at}/c/growth/team")
        await window.set_viewport_size({"width": 1280, "height": 800})
        await is_at("team", "growth/team")

        await keys.press("Control+/")
        await expect(window.get_by_role("dialog", name="Keyboard shortcuts")).to_be_visible()
        await keys.press("Escape")
        await expect(window.get_by_role("dialog")).to_have_count(0)
    assert "failed" not in space.said.read_text()
