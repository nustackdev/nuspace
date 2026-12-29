"""Blocks that come with nuspace, picked from the menu and used by hand."""

from __future__ import annotations

import pytest
from opened import OpenedSpace
from playwright.async_api import expect


pytestmark = pytest.mark.timeout(120)


async def test_blocks_from_the_menu_are_used_in_two_windows(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    window, other = await browser.new_page(), await browser.new_page()

    def block(window, at):
        return window.locator("[data-block]:visible").nth(at)

    async def add(title, at):
        """Pick it in the menu of the input line, below the ones that are there."""
        await (
            window.get_by_placeholder("Write, or press / for blocks")
            .locator("visible=true")
            .click()
        )
        await window.keyboard.type(f"/{title}")
        await expect(window.get_by_role("listbox").get_by_role("option").first).to_contain_text(
            title
        )
        await window.keyboard.press("Enter")
        await expect(window.locator("[data-block]:visible")).to_have_count(at + 1)

    async with space:
        await window.goto(f"http://127.0.0.1:{space.port}")
        await window.get_by_role("button", name="Add a page").click()
        await window.keyboard.press("Enter")
        await expect(window.get_by_label("New block")).to_be_focused()
        for at, title in enumerate(("Text input", "Slider", "Table", "Unit converter")):
            await add(title, at)
        await other.goto(window.url)

        text = [block(each, 0).get_by_role("textbox") for each in (window, other)]
        await text[0].fill("Basil")
        await text[0].press("Enter")
        await expect(text[1]).to_have_value("Basil")

        # Its label and its range, under Config.
        await block(window, 1).get_by_role("button", name="Config").click()
        config = window.get_by_role("dialog")
        await expect(config.get_by_label("Label")).to_have_value("slider")
        await config.get_by_label("Label").fill("How hot it is")
        await config.get_by_label("Label").press("Enter")
        await config.get_by_label("Max").fill("50")
        await config.get_by_label("Max").press("Enter")
        await window.keyboard.press("Escape")
        await expect(block(other, 1)).to_contain_text("How hot it is")
        await block(other, 1).get_by_role("slider").press("End")
        slider = block(window, 1).get_by_role("slider")
        await expect(slider).to_have_attribute("aria-valuenow", "50")

        cell = block(window, 2).get_by_role("row").nth(1).get_by_role("gridcell").nth(1)
        await cell.dblclick()
        await window.keyboard.type("Mint")
        await window.keyboard.press("Enter")
        await expect(block(other, 2)).to_contain_text("Mint")

        await block(window, 3).get_by_text("Temperature").click()
        await expect(block(other, 3)).to_contain_text("°F")
        amounts = block(other, 3).get_by_role("textbox")
        await amounts.first.fill("100")
        await amounts.first.press("Enter")
        await expect(block(window, 3).get_by_role("textbox").nth(1)).to_have_value("212")

    async with space:
        await expect(window.get_by_role("status", name="Connected")).to_be_visible()
        await window.reload()
        await expect(text[0]).to_have_value("Basil")
        await expect(slider).to_have_attribute("aria-valuenow", "50")
        await expect(block(window, 2)).to_contain_text("Mint")
    assert "failed" not in space.said.read_text()
