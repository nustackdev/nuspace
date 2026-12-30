"""The way in: a new space, a Page, some text, and all of it there again."""

from __future__ import annotations

import pytest
from opened import OpenedSpace
from playwright.async_api import expect


pytestmark = pytest.mark.timeout(120)

FIRST = "Hello there, this is prose"
SECOND = "And this is below it"


def blocks(window):
    """The editors of the Blocks, top first."""
    return window.locator(".ProseMirror")


async def test_what_is_written_is_there_after_a_reload_and_a_restart(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    at = f"http://127.0.0.1:{space.port}"
    window, other = await browser.new_page(), await browser.new_page()
    # A hidden window draws no frames.
    await window.bring_to_front()

    async def shows(window, *texts):
        await expect(blocks(window)).to_have_text(list(texts))
        await expect(window).to_have_url(f"{at}/c/page")
        await expect(window.locator("[data-row-cell]")).to_have_text(["sys", "web", "page"])

    async with space:
        await window.goto(at)
        await expect(window.get_by_text("There are no pages yet")).to_be_visible()
        await window.get_by_role("button", name="Add a page").first.click()
        await expect(window.get_by_role("dialog").get_by_text("Empty", exact=True)).to_be_visible()
        await window.keyboard.press("Enter")
        line = window.get_by_placeholder("Write, or press / for blocks")
        await expect(line).to_be_focused()

        await window.keyboard.type(FIRST)
        await expect(blocks(window)).to_be_focused()
        await expect(blocks(window)).to_have_text(FIRST)
        await window.keyboard.press("Control+Enter")
        await expect(line).to_be_focused()
        await window.keyboard.type(SECOND)
        await shows(window, FIRST, SECOND)

        await other.goto(window.url)
        await shows(other, FIRST, SECOND)
        await window.keyboard.type(", live")
        await shows(other, FIRST, f"{SECOND}, live")

        await window.reload()
        await shows(window, FIRST, f"{SECOND}, live")

    async with space:
        # The windows that stayed open find the space by themselves, and write on.
        for each in (window, other):
            await expect(each.get_by_role("status", name="Connected")).to_be_visible()
            await shows(each, FIRST, f"{SECOND}, live")
        await blocks(other).first.click()
        await other.keyboard.press("End")
        await other.keyboard.type(", again")
        await shows(window, f"{FIRST}, again", f"{SECOND}, live")
        await window.goto(at)
        await shows(window, f"{FIRST}, again", f"{SECOND}, live")
    assert "failed" not in space.said.read_text()
