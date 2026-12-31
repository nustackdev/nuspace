"""Working with Blocks from the keyboard, as somebody does who writes."""

from __future__ import annotations

import re

import pytest
from opened import OpenedSpace
from playwright.async_api import expect


pytestmark = pytest.mark.timeout(120)

SPECS = """
import nustd.ui as ui
from nucell.recipe import Recipe
from nucell.spec import Spec
from nuspace.page import made


def button():
    return ui.ButtonRef("button").set("Press me")


def add_button():
    return made("button", cls=["block"], spec="space.button", version="1")


SPECS = (Spec("button", "1", button),)
RECIPES = (Recipe("button", "Something else.", add_button, {"title": "Button", "is_block": True}),)
"""


#: Notes on every frame that is drawn where the last Block on the screen begins.
WATCH = """() => {
    window.seen = []
    const look = () => {
        const shown = [...document.querySelectorAll("[data-block]")].filter((b) => !b.hidden)
        window.seen.push(Math.round(shown.at(-1).getBoundingClientRect().y))
        window.looking = requestAnimationFrame(look)
    }
    look()
}"""
SEEN = "() => { cancelAnimationFrame(window.looking); return window.seen }"


async def test_blocks_are_written_split_joined_added_and_removed(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it", SPECS)
    window = await browser.new_page()
    write = window.keyboard.type
    rows = window.locator("[data-block]:visible")
    line = window.get_by_placeholder("Write, or press / for blocks").locator("visible=true")
    menu = window.get_by_role("listbox")

    def editor(at):
        return rows.nth(at).locator(".ProseMirror")

    async def press(*keys):
        for key in keys:
            await window.keyboard.press(key)
            # The editor hears a moment later where the browser moved the caret.
            await window.wait_for_timeout(60)

    async def new_page():
        await press("Control+Alt+n")
        await expect(window.get_by_role("dialog").get_by_text("Empty", exact=True)).to_be_visible()
        await press("Enter")
        await expect(window.get_by_role("dialog")).to_have_count(0)
        await expect(line).to_be_focused()

    async def shows(*texts):
        """These Blocks, now and after a reload."""
        await expect(rows).to_have_text(list(texts))
        await window.reload()
        await expect(rows).to_have_text(list(texts))

    async def caret_in(at):
        await expect(editor(at)).to_be_focused()

    async with space:
        await window.goto(f"http://127.0.0.1:{space.port}")
        await expect(window.get_by_text("There are no pages yet")).to_be_visible()
        await new_page()
        await write("one")
        await caret_in(0)
        await press("Control+Enter")
        await write("four")
        await caret_in(1)

        # `/` between two, and what is picked lands there.
        await editor(0).click()
        await press("End", "Control+Enter", "/")
        await write("butt")
        await expect(menu.get_by_role("option")).to_have_count(1)
        await press("Enter")
        await shows("one", "Press me", "four")

        # Split in two at the caret, and joined again.
        await editor(2).click()
        await press("End", "ArrowLeft", "ArrowLeft", "Control+Enter")
        await caret_in(3)
        await shows("one", "Press me", "fo", "ur")
        await editor(3).click()
        await press("Home", "Backspace")
        await caret_in(2)
        await shows("one", "Press me", re.compile("^fo\\s*ur$"))

        # An empty one goes with Backspace, the caret into the one above.
        await editor(0).click()
        await press("End", "Control+Enter")
        await write("x")
        await caret_in(1)
        await press("Backspace")
        await expect(editor(1)).to_have_text("")
        await press("Backspace")
        await caret_in(0)

        # What is below a new one goes down once, and never comes back up. A few times, as it is a race.
        for _ in range(4):
            await press("Control+Enter")
            await window.evaluate(WATCH)
            await write("x")
            await caret_in(1)
            await window.wait_for_timeout(200)
            seen = await window.evaluate(SEEN)
            assert seen == sorted(seen)
            await press("Backspace", "Backspace")
            await caret_in(0)
        await write(" more")

        # Selected ones go, and come back to where they were.
        await press("Shift+ArrowDown", "Backspace")
        await expect(rows).to_have_count(1)
        await window.get_by_role("button", name="Undo").click()
        await shows("one more", "Press me", re.compile("^fo\\s*ur$"))

        # What was typed last is kept, however the Page is left.
        await new_page()
        await write("last")
        await caret_in(0)
        await write(" words")
        await window.go_back()
        await expect(rows).to_have_count(3)
        await window.go_forward()
        await shows("last words")
        await editor(0).click()
        await press("End")
        await write(", again")
        await shows("last words, again")
    assert "failed" not in space.said.read_text()
