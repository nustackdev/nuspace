"""The two menus of Recipes, by hand: what only a laid out page shows of them."""

from __future__ import annotations

import pytest
from opened import OpenedSpace
from playwright.async_api import expect

import nuspace
from nucell.store import ROOT


pytestmark = pytest.mark.timeout(120)


async def test_the_menus_narrow_scroll_and_add_by_keys_and_mouse(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    window = await browser.new_page()
    keys, mouse = window.keyboard, window.mouse
    options, lit = window.get_by_role("option"), window.locator("[role=option][data-selected=true]")
    blocks = window.locator("[data-block]:visible")
    line = window.get_by_label("New block").locator("visible=true")

    async with space:
        await window.goto(f"http://127.0.0.1:{space.port}")
        await window.get_by_role("button", name="Add a page").click()
        dialog = window.get_by_role("dialog", name="Add page")
        await expect(dialog.get_by_role("combobox")).to_be_focused()
        # No Page has a group.
        await expect(dialog.get_by_role("group", name="Groups")).to_have_count(0)
        await dialog.get_by_role("option", name="List").click()
        await expect(dialog).to_have_count(0)
        await expect(line).to_be_focused()

        await keys.type("/")
        await expect(lit).to_have_text("Prose")
        # The last one is far down, and comes into view with the keys.
        await keys.press("ArrowUp")
        await expect(lit).to_have_text("Unit converter")
        await expect(lit).to_be_in_viewport(ratio=1)
        # A pointer that rests lights nothing, whatever scrolls under it.
        box = await options.filter(has_text="Password").bounding_box()
        await mouse.move(box["x"] + 40, box["y"] + 4)
        await mouse.move(box["x"] + 40, box["y"] + 8)
        await expect(lit).to_have_text("Password generator")
        await mouse.wheel(0, -120)
        await window.wait_for_timeout(300)
        await expect(lit).to_have_text("Password generator")

        await keys.press("Tab")
        await expect(options).to_have_text(["Prose", "Text input"])
        await keys.type("slid")
        await expect(window.get_by_text("Not in text")).to_be_visible()
        await expect(line).to_be_focused()
        await keys.press("Enter")
        await expect(blocks).to_have_count(1)
        await expect(options).to_have_count(0)


async def test_the_menu_of_a_line_at_the_bottom_opens_above_it(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    window = await browser.new_page()
    line = window.get_by_label("New block").locator("visible=true")
    async with space:
        (page,) = await space.run(nuspace.add("nuspace.page", ROOT))
        await space.run(nuspace.add("nuspace.markdown", page, text="one\n\n" * 14))
        await window.goto(f"http://127.0.0.1:{space.port}/id/{page}")
        await expect(window.locator("[data-block]:visible")).to_contain_text("one")
        await line.click()
        await window.keyboard.type("/")
        menu = window.locator("[data-slot=popover-content]")
        await expect(menu).to_have_attribute("data-side", "top")
        await window.wait_for_timeout(300)
        above, at = await menu.bounding_box(), await line.bounding_box()
        assert above["y"] >= 8
        assert above["y"] + above["height"] <= at["y"]
        assert abs(above["x"] - at["x"]) < 2
        # It keeps its size while the list narrows.
        await window.keyboard.type("slid")
        await expect(window.get_by_role("option")).to_have_count(1)
        assert await menu.bounding_box() == above
