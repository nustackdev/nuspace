"""A Page that is a List, on the screen: worked on by hand, loaded as somebody scrolls, and what its switches turn off."""

from __future__ import annotations

import pytest
from blocks import add_page, body, drag, grab, open_page, row, select, shows, until_right
from opened import OpenedSpace
from person import Person
from playwright.async_api import expect
from testing_specs import Read, Switches

import nuspace
import nustd.kv as kv
from nucell.cell import Cell
from nucell.run import Runs
from nucell.store import ROOT
from nucell_std.state import state
from nuspace.cell import move


pytestmark = pytest.mark.timeout(180)

SCROLLER = """() =>
    document.querySelector("[data-page]").closest("[data-radix-scroll-area-viewport]")"""


async def _names(space, page):
    """The ids of what is in it, as the sidebar has them."""
    return await space.run(Cell.from_id(page).children().to_list())


async def test_a_list_is_added_to_ordered_and_emptied(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    window, other = await browser.new_page(), await browser.new_page()
    write, press = window.keyboard.type, window.keyboard.press
    async with space:
        page, (a, b, c) = await open_page(space, window, "a", "b", "c", recipe="nuspace.list")
        (nested,) = await space.run(nuspace.add("nuspace.page", page))
        d = (await space.run(nuspace.add("nuspace.markdown", page, text="d")))[0]
        await other.goto(f"http://127.0.0.1:{space.port}/id/{page}")
        await shows(window, "a", "b", "c", "d")

        # Between two, by the `+` of the first. The text is there the whole time.
        await body(window, "a").hover()
        await row(window, "a").get_by_role("button", name="Add a line below").click()
        await write("new")
        await shows(window, "a", "new", "b", "c", "d")
        await shows(other, "a", "new", "b", "c", "d")
        await expect(body(window, "new").locator(".ProseMirror")).to_be_focused()

        # Dragged: only a gap takes it, also at the side of a Block.
        await drag(window, "d", "a", across=0.97, down=0.2)
        await expect(window.get_by_text("Side by side")).to_have_count(0)
        await window.mouse.up()
        await shows(window, "d", "a", "new", "b", "c")
        new = (await _names(space, page))[2]
        assert await _names(space, page) == [d, a, new, b, c, nested]
        await drag(window, "d", "c", down=0.8)
        await window.mouse.up()
        await shows(other, "a", "new", "b", "c", "d")
        assert await _names(space, page) == [a, new, b, c, d, nested]

        # Two of them by key, as one.
        await select(window, "b")
        await press("Shift+ArrowUp")
        for _ in range(2):
            await press("Control+ArrowUp")
        await shows(window, "new", "b", "a", "c", "d")

        # What is moved in the sidebar moves here.
        await space.run(move(d, page, new))
        await shows(window, "d", "new", "b", "a", "c")

        # Removed and brought back, and still so after a reload.
        await select(window, "new")
        await press("Shift+ArrowDown")
        await press("Delete")
        await shows(window, "d", "a", "c")
        await window.get_by_role("button", name="Undo").click()
        await shows(window, "d", "new", "b", "a", "c")
        assert await _names(space, page) == [d, new, b, a, c, nested]

        # Once more after one that came back was dragged elsewhere.
        await drag(window, "new", "d", down=0.2)
        await window.mouse.up()
        await shows(window, "new", "d", "b", "a", "c")
        await select(window, "a")
        await press("Delete")
        await shows(window, "new", "d", "b", "c")
        await window.get_by_role("button", name="Undo").last.click()
        await shows(window, "new", "d", "b", "a", "c")
        await window.reload()
        await shows(window, "new", "d", "b", "a", "c")
    assert "failed" not in space.said.read_text()


async def test_the_sidebar_and_a_list_have_the_same_order(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    window = await browser.new_page()
    here = Person(window)
    async with space:
        page, ids = await add_page(space, "a", "b", "c", recipe="nuspace.list")
        await space.run(Cell.from_id(page).set_name("plan"))
        for id, name in zip(ids, ("one", "two", "three"), strict=True):
            await space.run(Cell.from_id(id).set_name(name))
        await window.goto(f"http://127.0.0.1:{space.port}/c/plan")
        await shows(window, "a", "b", "c")
        await here.row("plan").hover()
        await here.row("plan").get_by_label("Expand").click()
        await here.lists("Space", "sys", "web", "plan", ".one", ".two", ".three")

        # In the sidebar, onto the gap above the first.
        await here.drag(here.row("three"), here.row("one"), 0.5, 0.05, "Move here")
        await shows(window, "c", "a", "b")
        # And on the Page.
        await drag(window, "a", "b", down=0.9)
        await window.mouse.up()
        await here.lists("Space", "sys", "web", "plan", ".three", ".two", ".one")
    assert "failed" not in space.said.read_text()


def _titled(window, nr):
    return window.locator("[data-block] h2").get_by_text(f"Nr {nr}", exact=True)


async def _long(space, recipe, count):
    """A Page with that many Blocks, each some lines tall, by their ids."""
    lines = "\n\n".join(["A line of its own."] * 3)
    return await add_page(space, *(f"## Nr {nr}\n\n{lines}" for nr in range(count)), recipe=recipe)


async def _scroll(window):
    scroller = await window.evaluate_handle(SCROLLER)
    return await scroller.evaluate(
        "(it) => ({top: it.scrollTop, left: it.scrollHeight - it.clientHeight - it.scrollTop})"
    )


async def _still(window):
    """Wait until it is scrolled no more, and nothing more comes."""
    last, held = None, 0
    while held < 8:
        now = await _scroll(window)
        held = held + 1 if now == last else 0
        last = now
        await window.wait_for_timeout(60)
    return last


async def _places(window):
    """Where the titles are that are in view."""
    said = "(all) => all.map((it) => [it.textContent, Math.round(it.getBoundingClientRect().y)])"
    all_ = await window.locator("[data-block] h2").evaluate_all(said)
    return {name: y for name, y in all_ if 80 < y < 700}


async def test_a_lazy_list_opens_at_its_end_and_loads_up_without_a_jump(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    window = await browser.new_page()
    async with space:
        page, ids = await _long(space, "testing.longtail", 80)
        await window.goto(f"http://127.0.0.1:{space.port}/id/{page}")
        await expect(_titled(window, 79)).to_be_in_viewport()
        assert (await _still(window))["left"] <= 2

        async def ran():
            """Of how many there was a Run."""
            some = [await space.run(Runs.by_cell(id).first().exists()) for id in ids]
            assert some == sorted(some)
            return sum(some)

        # Only those run that are loaded, and only those near the view are drawn.
        assert await ran() == 30
        assert await window.locator("[data-block]").count() < 30

        # One comes at the end, and it stays there.
        ids += await space.run(nuspace.add("nuspace.markdown", page, text="## Nr 80\n\nMore"))
        await expect(_titled(window, 80)).to_be_in_viewport()
        assert (await _still(window))["left"] <= 2

        # Up to the edge of what is loaded: more comes above, and what is in view stays there.
        await _titled(window, 80).hover()
        await window.mouse.wheel(0, 500 - (await _scroll(window))["top"])
        await window.wait_for_timeout(100)
        seen = await _places(window)
        # It comes a part at a time, and no further than the view needs.
        assert 31 < await until_right(ran, lambda count: count > 31) < 60
        await _still(window)
        now = await _places(window)
        assert {*seen} & {*now}
        assert all(abs(now[name] - seen[name]) <= 1 for name in {*seen} & {*now})
        # Somebody reads above, so what comes at the end moves nothing.
        ids += await space.run(nuspace.add("nuspace.markdown", page, text="## Nr 81"))
        await _still(window)
        assert await _places(window) == now

        # All the way up.
        async def to_the_top():
            await window.mouse.wheel(0, -3000)
            return await _titled(window, 0).count() and (await _scroll(window))["top"] == 0

        await until_right(to_the_top, bool)
        await expect(_titled(window, 0)).to_be_in_viewport()
        assert await ran() == 82
    assert "failed" not in space.said.read_text()


async def test_a_long_list_opens_at_a_block_and_loads_both_ways(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    window = await browser.new_page()
    async with space:
        page, ids = await _long(space, "testing.longbook", 100)
        await space.run(kv.atomic(state(Read, page).last.set(ids[50])))
        await window.goto(f"http://127.0.0.1:{space.port}/id/{page}")
        await expect(_titled(window, 50)).to_be_in_viewport()
        # More came above it, and it is still on top.
        await expect(_titled(window, 49)).to_have_count(1)
        await _still(window)
        assert 0 < (await _titled(window, 50).bounding_box())["y"] < 200
        await expect(_titled(window, 0)).to_have_count(0)
        await expect(_titled(window, 99)).to_have_count(0)
        await _titled(window, 50).hover()

        async def to(nr, way):
            await window.mouse.wheel(0, way)
            return await _titled(window, nr).count()

        await until_right(lambda: to(99, 3000), bool)
        await until_right(lambda: to(0, -3000), bool)
        await expect(window.locator("[data-block] h2")).to_have_count(100)
    assert "failed" not in space.said.read_text()


async def test_a_feed_takes_the_newest_on_top_and_loads_down(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    window = await browser.new_page()
    async with space:
        page, ids = await _long(space, "testing.longfeed", 60)
        await window.goto(f"http://127.0.0.1:{space.port}/id/{page}")
        await expect(_titled(window, 0)).to_be_in_viewport()
        await expect(window.locator("[data-block] h2")).to_have_count(30)

        async def on_top(nr):
            (new,) = await space.run(nuspace.add("nuspace.markdown", page, text=f"## Nr {nr}"))
            await space.run(move(new, page, ids[0]))
            ids.insert(0, new)

        # It is read further down, and stays there as one comes on top.
        await _titled(window, 0).hover()
        await window.mouse.wheel(0, 900)
        await _still(window)
        seen = await _places(window)
        await on_top(100)
        await expect(_titled(window, 100)).to_have_count(1)
        await _still(window)
        assert await _places(window) == seen

        async def to_the_end():
            await window.mouse.wheel(0, 3000)
            return await _titled(window, 59).count() and (await _scroll(window))["left"] <= 2

        await until_right(to_the_end, bool)
        await expect(window.locator("[data-block] h2")).to_have_count(61)
    assert "failed" not in space.said.read_text()


async def test_a_message_is_added_to_a_chat_at_its_end(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    window = await browser.new_page()
    async with space:
        page, _ = await _long(space, "nuspace.chat", 12)
        await window.goto(f"http://127.0.0.1:{space.port}/id/{page}")
        await expect(_titled(window, 11)).to_be_in_viewport()
        # Bare: no menu, no `+`.
        await expect(window.locator("[data-block-gutter]")).to_have_count(0)
        await window.get_by_label("New block").click()
        await window.keyboard.type("hi there")
        text = window.locator("[data-block] .ProseMirror", has_text="hi there")
        await expect(text).to_be_in_viewport()
        await expect(text).to_be_focused()
        assert (await _still(window))["left"] <= 2
    assert "failed" not in space.said.read_text()


@pytest.mark.parametrize("recipe", ["testing.switched", "testing.switchedlist"])
async def test_what_is_switched_off_and_on_while_the_page_is_open(tmp_path, browser, recipe):
    space = OpenedSpace(tmp_path / "it")
    window = await browser.new_page()
    lines, plus = window.get_by_label("New block"), window.locator("[data-block-add]")

    async def menu():
        await row(window, "a").hover()
        await row(window, "a").get_by_role("button", name="Block options").click()
        items = await window.get_by_role("menuitem").all_inner_texts()
        await window.keyboard.press("Escape")
        await expect(window.get_by_role("menu")).to_have_count(0)
        return {item.split("\n")[-1] for item in items} - {"Copy ID", "Restart"}

    async with space:
        page, _ = await open_page(space, window, "a", "b", recipe=recipe)
        said = state(Switches, page)

        async def switch(slot, on):
            await space.run(kv.atomic(slot.set(on)))

        # Nothing: no line, no `+`, no drag, and no key that does one of them.
        for slot in (said.arrange, said.add, said.remove):
            await switch(slot, False)
        await expect(lines).to_have_count(0)
        await expect(plus).to_have_count(0)
        await until_right(menu, lambda offered: offered == set())
        for key in ("Delete", "Control+ArrowDown"):
            await window.keyboard.press(key)
        await grab(window, "a")
        await expect(window.locator("[data-drag-chip]")).to_have_count(0)
        await window.mouse.up()
        await window.keyboard.press("Escape")
        await shows(window, "a", "b")

        # Adding alone is at the end.
        await switch(said.add, True)
        await expect(lines).to_have_count(1)
        await expect(plus).to_have_count(0)
        await lines.click()
        await window.keyboard.type("c")
        await shows(window, "a", "b", "c")

        await switch(said.remove, True)
        await until_right(menu, lambda offered: offered == {"Move to page…", "Delete"})
        await switch(said.arrange, True)
        await until_right(
            menu,
            lambda offered: offered == {"Insert above", "Insert below", "Move to page…", "Delete"},
        )
        await drag(window, "c", "a", down=0.1)
        await window.mouse.up()
        await shows(window, "c", "a", "b")
        await select(window, "b")
        await window.keyboard.press("Delete")
        await shows(window, "c", "a")

        await switch(said.width, "full")
        column = window.locator("[data-page] > div").first
        await until_right(
            lambda: column.evaluate("(it) => it.offsetWidth === it.parentElement.offsetWidth"), bool
        )
        await expect(window.locator("[data-page-tail]")).to_have_count(0)
    assert "failed" not in space.said.read_text()


async def test_a_block_is_moved_to_a_page_that_is_picked(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    window = await browser.new_page()
    async with space:
        there, _ = await add_page(space, "one")
        await space.run(Cell.from_id(there).set_name("q3-goals"))
        for _ in range(45):
            await space.run(nuspace.add("nuspace.page", ROOT))
        _, (a, _) = await open_page(space, window, "a", "b")
        # One inside the Block itself is not offered.
        (inner,) = await space.run(nuspace.add("nuspace.page", a))
        await space.run(Cell.from_id(inner).set_name("q3-inner"))
        await row(window, "a").hover()
        await row(window, "a").get_by_role("button", name="Block options").click()
        await window.get_by_role("menuitem", name="Move to page").click()
        options = window.get_by_role("dialog").get_by_role("option")
        await options.get_by_text("More pages").click()
        await expect(options.get_by_text("More pages")).to_have_count(0)
        await window.keyboard.type("q3-g")
        await expect(options).to_have_count(1)
        await window.keyboard.press("Enter")
        await shows(window, "b")
        await window.goto(f"http://127.0.0.1:{space.port}/c/q3-goals")
        await shows(window, "one", "a")
    assert "failed" not in space.said.read_text()
