"""Blocks dragged from Page to Page, on a desk and out of the tray: where they land, and what they keep."""

from __future__ import annotations

import pytest
from blocks import add_page, body, drag, grab, row, shows, until_right
from opened import OpenedSpace
from person import Person
from playwright.async_api import expect

import nustd.kv as kv
from nucell.cell import Cell
from nucell.run import Runs
from nucell_std.state import state
from nuspace.web.desks import Desks


pytestmark = pytest.mark.timeout(240)


async def _named(space, name, *texts, recipe="nuspace.page"):
    page, ids = await add_page(space, *texts, recipe=recipe)
    await space.run(Cell.from_id(page).set_name(name))
    return page, ids


async def _beside(space, window, *pages):
    """These Pages side by side on a desk, all of each in the window."""
    column = {"width": 500, "panes": []}
    links = [{"cell": page, "params": {}} for page in pages]
    columns = [{**column, "panes": [{"share": 1, "original": link}]} for link in links]
    items = state(Desks, Cell.from_path("/web")).desks["favorite"].entries
    await space.run(kv.atomic(items.set_item("side", {"kind": "strip", "columns": columns})))
    await window.set_viewport_size({"width": 300 + 500 * len(pages), "height": 800})
    await window.goto(f"http://127.0.0.1:{space.port}/d/favorite/side")
    return Person(window)


async def test_blocks_go_between_layouts_and_lists_on_a_desk(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    window = await browser.new_page()
    async with space:
        one, _ = await _named(space, "one", "a", "b", "c")
        two, _ = await _named(space, "two", "d", "e")
        three, _ = await _named(space, "three", "p", "q", "r", recipe="nuspace.list")
        four, _ = await _named(space, "four", "s", "t", recipe="nuspace.list")
        here = await _beside(space, window, one, two, three, four)
        one_, two_, three_, four_ = [here.viewer(n) for n in ("one", "two", "three", "four")]
        up = window.mouse.up

        # Layout to Layout, beside a Block. The mark is on the one it is over, and on no other.
        await drag(one_, "a", "d", across=0.9, onto=two_)
        await expect(two_.get_by_text("Side by side")).to_be_visible()
        await expect(one_.get_by_text("Side by side")).to_have_count(0)
        await up()
        await shows(two_, [["d"], ["a"]], "e")
        await shows(one_, "b", "c")
        # Into a column, and a gap between rows.
        await drag(one_, "b", "a", down=0.65, onto=two_)
        await up()
        await shows(two_, [["d"], ["a", "b"]], "e")
        await drag(one_, "c", "e", down=0.2, onto=two_)
        await up()
        await shows(two_, [["d"], ["a", "b"]], "c", "e")
        await shows(one_)

        # Layout to List: a gap, also at the side of a Block.
        await drag(two_, "a", "q", across=0.95, down=0.2, onto=three_)
        await expect(three_.get_by_text("Side by side")).to_have_count(0)
        await up()
        await shows(three_, "p", "a", "q", "r")
        await shows(two_, [["d"], ["b"]], "c", "e")
        # List to List, on top, and to an empty Page.
        await drag(three_, "p", "s", down=0.2, onto=four_)
        await up()
        await shows(four_, "p", "s", "t")
        await shows(three_, "a", "q", "r")
        await grab(three_, "r")
        box = await one_.locator("[data-page]").bounding_box()
        await window.mouse.move(box["x"] + 200, box["y"] + 200, steps=5)
        await up()
        await shows(one_, "r")
        # List to Layout, into a column.
        await drag(three_, "q", "b", down=0.65, onto=two_)
        await up()
        await shows(two_, [["d"], ["b", "q"]], "c", "e")
        await shows(three_, "a")

        # Escape leaves it where it is. So does a drop on nothing.
        await drag(four_, "t", "d", across=0.9, onto=two_)
        await window.keyboard.press("Escape")
        await up()
        await grab(four_, "t")
        await window.mouse.move(700, 5, steps=4)
        await up()
        await shows(four_, "p", "s", "t")

        # The sidebar has them where they are now, and so has a window that opens later.
        await window.reload()
        await shows(two_, [["d"], ["b", "q"]], "c", "e")
        await shows(four_, "p", "s", "t")
        for page, count in ((two, 5), (three, 1), (four, 3)):
            assert await space.run(Cell.from_id(page).children().count()) == count
    said = space.said.read_text()
    assert "failed" not in said
    assert "could not do it" not in said


async def test_a_block_goes_between_the_tray_and_the_stage(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    window = await browser.new_page()
    # Room for two windows of the tray.
    await window.set_viewport_size({"width": 2000, "height": 1000})
    here = Person(window)
    async with space:
        await _named(space, "one", "a", "b")
        await _named(space, "two", "c", recipe="nuspace.list")
        await _named(space, "three", "d")
        await window.goto(f"http://127.0.0.1:{space.port}/c/one")
        await shows(here.viewer("one"), "a", "b")
        await here.drag(here.row("two"), here.bar, says="Open in tray")
        two = here.small("two")
        await shows(two, "c")
        await drag(here.viewer("one"), "a", "c", down=0.65, onto=two)
        # What is under the window in the tray shows nothing of it.
        await window.mouse.up()
        await shows(two, "c", "a")
        await shows(here.viewer("one"), "b")
        await drag(two, "c", "b", across=0.1, onto=here.viewer("one"))
        await expect(here.viewer("one").get_by_text("Side by side")).to_be_visible()
        await window.mouse.up()
        await shows(here.viewer("one"), [["c"], ["b"]])
        await shows(two, "a")

        # From one of the tray to another.
        await here.drag(here.row("three"), here.bar, says="Open in tray")
        three = here.small("three")
        await shows(three, "d")
        await drag(two, "a", "d", down=0.1, onto=three)
        await window.mouse.up()
        await shows(three, "a", "d")
        await shows(two)
    assert "failed" not in space.said.read_text()


async def test_a_block_keeps_what_it_has_and_runs_anew(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    window = await browser.new_page()
    async with space:
        pages = [
            (await _named(space, "one", "a", "b"))[0],
            (await _named(space, "two", "c", recipe="nuspace.list"))[0],
        ]
        here = await _beside(space, window, *pages)
        one, two = here.viewer("one"), here.viewer("two")
        # Typed just now, and dragged with the caret in it.
        await body(one, "a").locator(".ProseMirror").click()
        await window.keyboard.press("End")
        await window.keyboard.type("nd so on")
        id = await row(one, "andsoon").get_attribute("data-block")
        await drag(one, "andsoon", "c", down=0.65, onto=two)
        await window.mouse.up()
        await shows(two, "c", "andsoon")
        text = body(two, "andsoon").locator(".ProseMirror")
        await expect(text).to_have_text("and so on")

        async def runs():
            states = Runs.by_cell(id).map(lambda run: run.state)
            return await space.run(states.to_list())

        await until_right(runs, lambda now: sorted(now) == ["cancelled", "going"])
        # And it goes on there.
        await text.click()
        await window.keyboard.press("End")
        await window.keyboard.type("!")
        await window.reload()
        await shows(two, "c", "andsoon!")
        await shows(one, "b")
    assert "failed" not in space.said.read_text()


async def test_a_block_that_was_taken_out_meanwhile_lands_nowhere(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    window = await browser.new_page()
    async with space:
        first, (a, _) = await _named(space, "one", "a", "b")
        second, _ = await _named(space, "two", "c", "d")
        here = await _beside(space, window, first, second)
        one, two = here.viewer("one"), here.viewer("two")
        await drag(one, "a", "c", across=0.9, onto=two)
        await expect(two.get_by_text("Side by side")).to_be_visible()
        # Still in the hand as somebody else removes it.
        await space.run(Cell.from_id(a).detach())
        await shows(one, "b")
        await window.mouse.up()
        await expect(window.get_by_text(f"cell {a} is not in the space")).to_be_visible()
        await shows(two, "c", "d")
        assert await space.run(Cell.from_id(a).parent().is_null())
        # All goes on.
        await drag(one, "b", "c", across=0.9, onto=two)
        await window.mouse.up()
        await shows(two, [["c"], ["b"]], "d")
    assert "failed" not in space.said.read_text()


async def test_a_page_that_is_scrolled_or_takes_nothing(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    window = await browser.new_page()
    async with space:
        many = [f"{nr}x" for nr in range(40)]
        kinds = {
            "one": (["a", "b"], "nuspace.page"),
            "two": (many, "nuspace.list"),
            # Nothing is added there, and there nothing is moved.
            "three": (["c"], "testing.report"),
            "four": (["e"], "testing.switched"),
        }
        pages = [
            (await _named(space, name, *texts, recipe=recipe))[0]
            for name, (texts, recipe) in kinds.items()
        ]
        here = await _beside(space, window, *pages)
        one, two, three, four = [here.viewer(n) for n in ("one", "two", "three", "four")]
        for closed, text in ((three, "c"), (four, "e")):
            await drag(one, "a", text, across=0.9, onto=closed)
            await expect(closed.get_by_text("Side by side")).to_have_count(0)
            await window.mouse.up()
        await shows(one, "a", "b")

        # Held at the lower edge, it scrolls to its end, and the Block lands there.
        await grab(one, "a")
        box = await two.bounding_box()
        x, bottom = box["x"] + box["width"] / 2, box["y"] + box["height"]
        await window.mouse.move(x, bottom - 100, steps=4)
        await window.mouse.move(x, bottom - 5, steps=4)
        await expect(body(two, "39x")).to_be_in_viewport()
        box = await body(two, "39x").bounding_box()
        for nudge in range(20):
            await window.mouse.move(x + nudge % 2, box["y"] + 2)
            await window.wait_for_timeout(20)
            box = await body(two, "39x").bounding_box()
        await window.mouse.up()
        await shows(two, *many[:-1], "a", "39x")
        await shows(one, "b")
    assert "failed" not in space.said.read_text()
