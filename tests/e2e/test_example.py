"""The space in ``examples``, as the README has it: its own Block, picked with ``/``, live and kept."""

from __future__ import annotations

from pathlib import Path

import pytest
from opened import OpenedSpace
from playwright.async_api import expect


pytestmark = pytest.mark.timeout(120)

SPECS = Path(__file__).parents[2] / "examples" / "counter" / "specs" / "space.py"


async def test_the_counter_counts_in_all_windows(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it", SPECS.read_text())
    window = await browser.new_page()

    async with space:
        await window.goto(f"http://127.0.0.1:{space.port}")
        await window.get_by_role("button", name="Add a page").click()
        await window.keyboard.press("Enter")
        await expect(window.get_by_label("New block")).to_be_focused()
        await window.keyboard.type("/counter")
        await window.keyboard.press("Enter")
        block = window.locator("[data-block]:visible")
        await expect(block).to_contain_text("0")
        await block.get_by_role("button", name="Add one").click(click_count=2)
        await expect(block).to_contain_text("2")
        other = await browser.new_page()
        await other.goto(window.url)
        await expect(other.locator("[data-block]:visible")).to_contain_text("2")

    async with space:
        await expect(window.get_by_role("status", name="Connected")).to_be_visible()
        await window.reload()
        await expect(window.locator("[data-block]:visible")).to_contain_text("2")
    assert "failed" not in space.said.read_text()
