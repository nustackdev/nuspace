"""Blocks side by side: dragged by their grip, made wider, written in, and moved to another Page."""

from __future__ import annotations

import asyncio
import re

import pytest
from opened import OpenedSpace
from playwright.async_api import expect

import nuspace
import nustd.kv as kv
from nucell.store import ROOT
from nucell_std.state import state
from nuspace.page.arrangement import LayoutState


pytestmark = pytest.mark.timeout(120)

#: The Blocks of the Page by their texts, a strip as its columns.
ROWS = """() => [...document.querySelectorAll("[data-layout-row]")].map((row) => {
    const text = (it) => it.innerText.replace(/\\s+/g, "")
    const texts = (at) => [...at.querySelectorAll("[data-block]")]
        .filter((it) => !it.hidden).map(text)
    return row.dataset.block ? text(row)
        : [...row.querySelectorAll("[data-layout-column]")].map(texts)
})"""


async def _open(space, window, *texts, recipe="nuspace.page"):
    """A new Page in the window, with a Block of each text, by their ids."""
    (page,) = await space.run(nuspace.add(recipe, ROOT))
    ids = [(await space.run(nuspace.add("nuspace.markdown", page, text=it)))[0] for it in texts]
    await window.goto(f"http://127.0.0.1:{space.port}/id/{page}")
    await expect(window.locator("[data-block] .ProseMirror")).to_have_count(len(texts))
    return page, ids


async def _shows(window, *rows):
    await _until(lambda: window.evaluate(ROWS), lambda seen: seen == list(rows))


async def _until(ask, right):
    """Ask until the answer is right, and return it."""
    async with asyncio.timeout(20):
        while not right(answer := await ask()):
            await asyncio.sleep(0.05)
    return answer


async def _grab(window, block):
    """Press on the grip of the Block with this text, and begin to drag."""
    row = window.locator("[data-block]", has_text=_only(block))
    await row.hover()
    grip = await row.get_by_role("button", name="Block options").bounding_box()
    x, y = grip["x"] + grip["width"] / 2, grip["y"] + grip["height"] / 2
    await window.mouse.move(x, y)
    await window.mouse.down()
    await window.mouse.move(x + 8, y + 8)


async def _drag(window, block, to, across=0.5, down=0.5):
    """Drag a Block onto another one, that far across it and down."""
    await _grab(window, block)
    box = await _body(window, to).bounding_box()
    at = box["x"] + box["width"] * across, box["y"] + box["height"] * down
    await window.mouse.move(*at, steps=4)


def _only(text):
    """These letters, with any space between them."""
    return re.compile("^" + r"\s*".join(text) + "$")


def _body(window, text):
    row = window.locator("[data-block]", has_text=_only(text))
    return row.locator("[data-block-body]")


async def test_blocks_are_dragged_side_by_side_and_made_wider(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    window, other = await browser.new_page(), await browser.new_page()
    async with space:
        page, _ = await _open(space, window, "a", "b", "c", "d")
        await other.goto(f"http://127.0.0.1:{space.port}/id/{page}")

        # Beside one that is alone, it says so, and both windows have it.
        await _drag(window, "c", "a", across=0.9)
        await expect(window.get_by_text("Side by side")).to_be_visible()
        await expect(window.locator("[data-drag-chip]")).to_have_text("Block")
        await window.mouse.up()
        await _shows(window, [["a"], ["c"]], "b", "d")
        await _shows(other, [["a"], ["c"]], "b", "d")
        await expect(window.locator("[data-drag-chip]")).to_have_count(0)
        # Beside one of a strip, and below one in its column.
        await _drag(window, "d", "a", across=0.1)
        await expect(window.get_by_text("New column")).to_be_visible()
        await window.mouse.up()
        await _shows(window, [["d"], ["a"], ["c"]], "b")
        await _drag(window, "b", "a", down=0.65)
        await window.mouse.up()
        await _shows(window, [["d"], ["a", "b"], ["c"]])
        # Escape drops it. Out of the strip, and all on their own again.
        await _drag(window, "b", "c", across=0.9)
        await window.keyboard.press("Escape")
        await window.mouse.up()
        await expect(window.locator("[data-drag-chip]")).to_have_count(0)
        await _drag(window, "c", "d", across=0.5, down=-0.5)
        await window.mouse.up()
        await _shows(window, "c", [["d"], ["a", "b"]])

        # The handle between two columns. It stays so, and other windows follow.
        async def wide(it):
            columns = await it.locator("[data-layout-column]").all()
            boxes = [await column.bounding_box() for column in columns]
            return [round(box["width"]) for box in boxes]

        assert abs((await wide(window))[0] - (await wide(window))[1]) < 3
        handle = await window.locator("[data-page] [data-slot=resizable-handle]").bounding_box()
        x, y = handle["x"], handle["y"] + handle["height"] / 2
        await window.mouse.move(x, y)
        await window.mouse.down()
        await window.mouse.move(x - 150, y, steps=4)
        await window.mouse.up()
        left, right = await wide(window)
        assert right - left > 280
        await _until(lambda: wide(other), lambda seen: seen == [left, right])
        await window.reload()
        await _shows(window, "c", [["d"], ["a", "b"]])
        assert await wide(window) == [left, right]
    assert "failed" not in space.said.read_text()


async def test_blocks_side_by_side_are_written_in_and_removed(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    window = await browser.new_page()
    write = window.keyboard.type

    async def press(*keys):
        for key in keys:
            await window.keyboard.press(key)
            # The editor hears a moment later where the browser moved the caret.
            await window.wait_for_timeout(60)

    def editor(text):
        return _body(window, text).locator(".ProseMirror")

    async with space:
        await _open(space, window, "a", "b", "c", "end")
        await _drag(window, "c", "a", across=0.9)
        await window.mouse.up()
        await _drag(window, "b", "a", down=0.65)
        await window.mouse.up()
        await _shows(window, [["a", "b"], ["c"]], "end")

        # The caret goes down a column, to the top of the next, and on below.
        await editor("a").click()
        for text in ("b", "c", "end"):
            await press("ArrowDown")
            await expect(editor(text)).to_be_focused()
        await press("ArrowUp")
        await expect(editor("c")).to_be_focused()

        # A new one below goes into the column, from the keyboard and with `+`.
        await editor("a").click()
        await press("End", "Control+Enter")
        await write("x")
        await _shows(window, [["a", "x", "b"], ["c"]], "end")
        await _body(window, "c").hover()
        await (
            window.locator("[data-block]", has_text=_only("c"))
            .get_by_role("button", name="Add a line below")
            .click()
        )
        await write("y")
        await _shows(window, [["a", "x", "b"], ["c", "y"]], "end")
        await expect(editor("y")).to_be_focused()
        await editor("y").click()

        # Joined with the one above. The strip closes, and the caret is where it was.
        await press("Home", "Backspace")
        await _shows(window, [["a", "x", "b"], ["cy"]], "end")
        await editor("x").click()
        await press("Home", "Backspace")
        await _shows(window, [["ax", "b"], ["cy"]], "end")
        await press("End", "Shift+ArrowDown", "Backspace")
        await _shows(window, "cy", "end")
        await window.get_by_role("button", name="Undo").click()
        await _shows(window, [["ax", "b"], ["cy"]], "end")
        # The first of the strip goes, one of two is left, and is written on in the same place.
        await editor("ax").click()
        await press("Control+a", "Backspace", "Backspace")
        await expect(editor("b")).to_be_focused()
        await _shows(window, [["b"], ["cy"]], "end")
        await press("Control+a", "Backspace", "Backspace")
        await expect(editor("cy")).to_be_focused()
        await _shows(window, "cy", "end")
        await write("z")
        await _shows(window, "zcy", "end")
        await window.reload()
        await _shows(window, "zcy", "end")

        # Selected ones move by their row.
        await press("Escape")
        await _grab(window, "end")
        await window.mouse.up()
        await press("Control+ArrowUp")
        await _shows(window, "end", "zcy")
    assert "failed" not in space.said.read_text()


async def test_a_block_is_dragged_to_a_page_in_the_sidebar(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    window = await browser.new_page()
    async with space:
        there, _ = await _open(space, window, "one")
        await _open(space, window, "a", "b")
        # After /sys and /web.
        rows = window.get_by_role("tree").locator("[data-row-cell]")
        await _grab(window, "a")
        own = await rows.nth(3).bounding_box()
        await window.mouse.move(own["x"] + 40, own["y"] + 10, steps=4)
        await expect(rows.nth(3).locator("..")).to_contain_text("Already on this page")
        to = await rows.nth(2).bounding_box()
        await window.mouse.move(to["x"] + 40, to["y"] + 10, steps=4)
        await expect(rows.nth(2).locator("..")).to_contain_text("Move here")
        await window.mouse.up()
        await _shows(window, "b")
        await window.goto(f"http://127.0.0.1:{space.port}/id/{there}")
        await _shows(window, "one", "a")
    assert "failed" not in space.said.read_text()


async def test_a_long_page_reaches_what_is_deep_in_a_strip(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    window = await browser.new_page()
    async with space:
        (page,) = await space.run(nuspace.add("testing.longlog", ROOT))
        ids = []
        for nr in range(36):
            text = "\n\n".join([f"Nr {nr}", *["A line of its own."] * 5])
            ids += await space.run(nuspace.add("nuspace.markdown", page, text=text))
        # At the end a strip that is far taller than the window, its last Block halfway down.
        columns = [{"blocks": ids[15:30], "share": 0.5}, {"blocks": ids[30:], "share": 0.5}]
        alone = [{"kind": "block", "block": id} for id in ids[:15]]
        rows = [*alone, {"kind": "strip", "columns": columns}]
        await space.run(kv.atomic(state(LayoutState, page).rows.set(rows)))
        await window.goto(f"http://127.0.0.1:{space.port}/id/{page}")

        def nr(at):
            return window.locator(f'[data-block="{ids[at]}"]')

        # It follows its end, and what is far above isn't drawn.
        await expect(nr(29)).to_be_in_viewport()
        await expect(nr(0)).to_have_count(0)
        left, right = [await nr(at).bounding_box() for at in (15, 30)]
        assert left["y"] == right["y"]
        assert left["x"] + left["width"] < right["x"]
        await nr(29).hover()
        await window.mouse.wheel(0, -100000)
        await expect(nr(0)).to_be_in_viewport()
        await expect(nr(35)).to_have_count(0)
        # Up over the top is the last one.
        await nr(0).locator("p").first.click()
        await window.keyboard.press("Shift+ArrowDown")
        for _ in range(5):
            await window.wait_for_timeout(60)
            await window.keyboard.press("Shift+ArrowDown")
        await window.keyboard.press("ArrowUp")
        await expect(nr(35)).to_be_in_viewport()
    assert "failed" not in space.said.read_text()
