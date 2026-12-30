"""Kinds of Pages on the screen: scrolled by a program, at their end, and with nothing to add or remove."""

from __future__ import annotations

import asyncio

import pytest
from opened import OpenedSpace
from playwright.async_api import expect
from testing_specs import Seen

import nu
import nuspace
import nustd.kv as kv
from nucell.store import ROOT
from nucell_std.state import state


pytestmark = pytest.mark.timeout(120)

#: Tall enough that a few of them are more than the window shows.
TEXT = "\n\n".join(["A line of its own."] * 6)

SCROLL = """() => {
    const it = document.querySelector("[data-page]").closest("[data-radix-scroll-area-viewport]")
    return {top: it.scrollTop, height: it.clientHeight, max: it.scrollHeight - it.clientHeight}
}"""


async def _open(space, window, recipe, blocks):
    """A new Page of this kind in the window, with that many Blocks, by their ids."""
    (page,) = await space.run(nuspace.add(recipe, ROOT))
    ids = [await _add(space, page, nr) for nr in range(blocks)]
    await window.goto(f"http://127.0.0.1:{space.port}/c/@{page}")
    return page, ids


async def _add(space, page, nr):
    (block,) = await space.run(nuspace.add("nuspace.markdown", page, text=f"## Nr {nr}\n\n{TEXT}"))
    return block


async def _scrolled(window, there):
    """Wait until ``there`` of the scroll holds, and stays so."""
    held = 0
    async with asyncio.timeout(20):
        while held < 5:
            held = held + 1 if there(await window.evaluate(SCROLL)) else 0
            await window.wait_for_timeout(50)
    return await window.evaluate(SCROLL)


def _at_end(scroll):
    return scroll["max"] > 0 and scroll["max"] - scroll["top"] <= 2


async def test_a_program_reads_the_scroll_and_drives_it(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    window = await browser.new_page()
    async with space:
        page, ids = await _open(space, window, "testing.report", 8)
        seen = state(Seen, page)

        async def kept(ref, there):
            async with asyncio.timeout(20):
                while True:
                    said = await space.run(kv.atomic(nu.If(ref.exists(), ref.extract(), None)))
                    if said and there(said):
                        return said
                    await asyncio.sleep(0.05)

        async def go(way):
            await space.run(kv.atomic(seen.way.set(way)))

        await expect(window.locator("[data-block] h2")).to_have_count(8)
        await _scrolled(window, lambda at: at["top"] == 0 and at["max"] > 800)
        # As wide as a dashboard, or the window.
        column = window.locator("[data-page] > div").first
        wide = await column.evaluate("(it) => [it.offsetWidth, it.parentElement.offsetWidth]")
        assert wide == [min(1024, wide[1]), wide[1]]
        assert wide[1] > 900

        # The program reads what the person does.
        size = await kept(seen.size, lambda size: size["w"] == wide[1])
        await window.locator("[data-block]").first.hover()
        await window.mouse.wheel(0, 300)
        at = await kept(seen.scrolled, lambda at: at["top"] == 300)
        assert at["height"] == size["h"]
        assert await kept(seen.scroll, lambda at: at["top"] == 300) == at
        await window.set_viewport_size({"width": 1280, "height": 500})
        await kept(seen.size, lambda now: now["h"] == size["h"] - 300)

        # And drives it.
        await go("bottom")
        await _scrolled(window, _at_end)
        await kept(seen.scrolled, _at_end)
        await go("top")
        await _scrolled(window, lambda at: at["top"] == 0)
        await go(ids[4])
        await _scrolled(window, lambda at: at["top"] > 0)
        viewer = window.locator("[data-radix-scroll-area-viewport]:has([data-page])")
        place = await window.locator(f'[data-block="{ids[4]}"]').bounding_box()
        assert abs(place["y"] - (await viewer.bounding_box())["y"]) < 2
        # Done once: the person goes on from there.
        await window.mouse.wheel(0, -100000)
        await _scrolled(window, lambda at: at["top"] == 0)
        await go("follow")
        await _scrolled(window, _at_end)
        await go("stay")
        await kept(seen.scrolled, _at_end)
        await _add(space, page, 8)
        await expect(window.locator("[data-block] h2")).to_have_count(9)
        await _scrolled(window, lambda at: at["max"] - at["top"] > 100)


@pytest.mark.parametrize("recipe", ["testing.log", "testing.longlog"])
async def test_a_page_that_follows_stays_at_its_end_until_somebody_scrolls_up(
    tmp_path, browser, recipe
):
    space = OpenedSpace(tmp_path / "it")
    window = await browser.new_page()

    def titled(nr):
        return window.locator("[data-block] h2").get_by_text(f"Nr {nr}", exact=True)

    async with space:
        page, _ = await _open(space, window, recipe, 12)
        await expect(titled(11)).to_be_in_viewport()
        await _scrolled(window, _at_end)
        mounted = await window.locator("[data-block]").count()
        assert mounted < 12 if recipe == "testing.longlog" else mounted == 12
        for nr in (12, 13):
            await _add(space, page, nr)
            await expect(titled(nr)).to_be_in_viewport()
            await _scrolled(window, _at_end)

        # Up, and it stays there with what is in view in its place.
        await titled(13).hover()
        await window.mouse.wheel(0, -700)
        await _scrolled(window, lambda at: at["max"] - at["top"] > 600)
        first = window.locator("[data-block] h2:visible")
        places = (
            "(all) => all.map((it) => [it.textContent, Math.round(it.getBoundingClientRect().y)])"
        )
        before = [one for one in await first.evaluate_all(places) if 60 < one[1] < 700]
        assert before
        await _add(space, page, 14)
        await window.wait_for_timeout(1000)
        after = await first.evaluate_all(places)
        assert [one for one in after if 60 < one[1] < 700] == before
        assert not _at_end(await window.evaluate(SCROLL))

        # Back at the end it goes on.
        await window.mouse.wheel(0, 100000)
        await _scrolled(window, _at_end)
        await _add(space, page, 15)
        await expect(titled(15)).to_be_in_viewport()
        await _scrolled(window, _at_end)


async def test_a_page_offers_only_what_its_kind_has(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    window = await browser.new_page()
    rows = window.locator("[data-block]")
    line = window.get_by_label("New block")

    async def menu():
        """What the menu of the first Block offers."""
        await rows.first.hover()
        await rows.first.get_by_role("button", name="Block options").click()
        items = await window.get_by_role("menuitem").all_inner_texts()
        await window.keyboard.press("Escape")
        await expect(window.get_by_role("menu")).to_have_count(0)
        return [item.split("\n")[-1] for item in items]

    async with space:
        # Neither: no line, no `+`, no Delete, and no key that does one of them.
        await _open(space, window, "testing.report", 2)
        await expect(rows.locator(".ProseMirror")).to_have_count(2)
        await expect(line).to_have_count(0)
        assert await menu() == ["Copy ID", "Restart"]
        await expect(window.locator("[data-block-add]")).to_have_count(0)
        # The menu left it selected.
        for key in ("Delete", "Backspace"):
            await window.keyboard.press(key)
        await rows.first.locator(".ProseMirror").click()
        for key in ("Control+End", "Control+Enter", "Control+Home", "Backspace"):
            await window.keyboard.press(key)
        await rows.last.locator(".ProseMirror").click()
        for key in ("Control+Home", "Backspace", "Control+End", "ArrowDown"):
            await window.keyboard.press(key)
        await window.wait_for_timeout(300)
        await expect(rows).to_have_count(2)
        await expect(line).to_have_count(0)
        await expect(window.get_by_role("listbox")).to_have_count(0)

        # Only one of the two.
        await _open(space, window, "testing.notes", 1)
        await expect(line).to_have_count(1)
        assert await menu() == ["Copy ID", "Insert above", "Insert below", "Restart"]
        await window.keyboard.press("Delete")
        await line.click()
        await window.keyboard.type("more")
        await expect(rows).to_have_count(2)
    assert "failed" not in space.said.read_text()
