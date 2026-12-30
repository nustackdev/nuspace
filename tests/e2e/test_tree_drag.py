"""Dragging Cells in the sidebar: into another, between others and to the top, seen in all windows."""

from __future__ import annotations

import pytest
from opened import OpenedSpace
from playwright.async_api import expect

import nu
import nuspace
from nucell.cell import Cell, add
from nucell.store import ROOT


pytestmark = pytest.mark.timeout(120)


async def test_cells_are_dragged_in_the_tree(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    at = f"http://127.0.0.1:{space.port}"
    window, other = await browser.new_page(), await browser.new_page()
    mouse = window.mouse

    async def page(name, parent=ROOT):
        (id,) = await space.run(nuspace.add("nuspace.page", parent))
        await space.run(Cell.from_id(id).set_name(name))
        return id

    def row(name, on=window):
        text = on.get_by_text(name, exact=True)
        return on.locator("[role=treeitem][aria-level]:visible").filter(has=text)

    async def shows(*names, on=window):
        """The rows after ``/sys`` and ``/web``, each with a dot for every step it is in."""
        listed = on.locator("[role=treeitem][aria-level]:visible")
        said = "rows => rows.map(r => '.'.repeat(r.ariaLevel - 1) + r.innerText.trim())"

        async def now():
            return await listed.evaluate_all(said)

        for _ in range(200):
            if (await now())[2:] == list(names):
                return
            await on.wait_for_timeout(50)
        assert (await now())[2:] == list(names)

    async def unfold(name, on=window):
        await row(name, on).hover()
        await row(name, on).get_by_label("Expand").click()

    async def rest(x, y, mark="[data-drop-hint]"):
        """Hold what is dragged there until something shows."""
        # A real browser tells of a pointer that is still too, this one only of moves.
        for nudge in range(100):
            await mouse.move(x + nudge % 2, y)
            if await window.locator(mark).count():
                return
            await window.wait_for_timeout(20)

    async def over(name, part=0.5, left=0):
        """Hold it over a part of a row. The gaps count only once it has rested on the row."""
        box = await row(name).bounding_box()
        x, y = box["x"] + 110 - left, box["y"]
        await mouse.move(x, y + box["height"] / 2, steps=4)
        mark = "[data-drop-hint]" if part == 0.5 else "[data-drop-line]"
        await rest(x, y + box["height"] * part, mark)

    async def grab(name):
        box = await row(name).bounding_box()
        await mouse.move(box["x"] + 110, box["y"] + box["height"] / 2)
        await mouse.down()

    async def drag(name, onto, part=0.5, left=0, says=None):
        await grab(name)
        await over(onto, part, left)
        await expect(window.locator("[data-drop-hint]")).to_have_text(says)
        await mouse.up()
        await expect(window.locator("[data-drop-hint]")).to_have_count(0)

    async with space:
        growth = await page("growth")
        await page("release", growth)
        plan = await page("plan")
        await page("team")
        await space.run(nuspace.add("nuspace.markdown", plan, text="This is plan"))
        await window.goto(f"{at}/c/plan")
        await other.goto(f"{at}/c/plan")
        await window.bring_to_front()
        await unfold("plan")
        await shows("growth", "plan", ".markdown", "team")
        text = window.locator(".ProseMirror:visible")
        await expect(text).to_have_text("This is plan")
        node = await text.element_handle()

        # Into one that is folded, which unfolds. Its Page goes on, at its new address.
        await drag("plan", "growth", says="Move inside")
        await shows("growth", ".release", ".plan", "..markdown", "team")
        await expect(window).to_have_url(f"{at}/c/growth/plan")
        assert await node.evaluate("one => one.isConnected")
        # The other window hears of it, and keeps its own folds.
        await expect(other).to_have_url(f"{at}/c/growth/plan")
        await shows("growth", "team", on=other)
        await unfold("growth", other)
        await unfold("plan", other)
        await shows("growth", ".release", ".plan", "..markdown", "team", on=other)

        # It is there now, so it goes by the name of the one around it, in both.
        await space.run(Cell.from_id(growth).set_name("sales"))
        for one in (window, other):
            await expect(one).to_have_url(f"{at}/c/sales/plan")
            await expect(one.locator("main header")).to_contain_text("sales")
        await space.run(Cell.from_id(growth).set_name("growth"))
        await expect(window).to_have_url(f"{at}/c/growth/plan")

        # Between others: before one, after one, and out of its parent by going left.
        await drag("plan", "release", 0.1, says="Move here")
        await shows("growth", ".plan", "..markdown", ".release", "team")
        await drag("team", "release", 0.1, says="Move inside")
        await shows("growth", ".plan", "..markdown", ".team", ".release")
        await drag("plan", "release", 0.9, left=20, says="Move to top level")
        await shows("growth", ".team", ".release", "plan", ".markdown")
        await shows("growth", ".team", ".release", "plan", ".markdown", on=other)

        # Never into itself or below, and nothing into a Block or what runs the space.
        for name, onto, why in (
            ("growth", "team", "Can't move into itself"),
            ("team", "markdown", "Can't move in here"),
            ("team", "sys", "Can't move in here"),
        ):
            await drag(name, onto, says=why)
        for name in ("markdown", "sys"):
            await grab(name)
            box = await row("team").bounding_box()
            await mouse.move(box["x"] + 110, box["y"] + 14, steps=5)
            await expect(window.locator("[data-drop-hint]")).to_have_count(0)
            await mouse.up()
        await shows("growth", ".team", ".release", "plan", ".markdown")

        # A new name and a move from elsewhere, and it goes where it says.
        await space.run(Cell.from_id(growth).set_name("sales"))
        await shows("sales", ".team", ".release", "plan", ".markdown")
        await grab("sales")
        await over("team")
        await space.run(
            Cell.from_id(plan).append(await space.run(nu.Str(Cell.from_path("/sales/team"))))
        )
        await shows("sales", ".release", "plan", ".markdown", ".team")
        await over("team")
        await expect(window.locator("[data-drop-hint]")).to_have_text("Move inside")
        await mouse.up()
        await shows("plan", ".markdown", ".team", "..sales", "...release")
        # Below all rows is the top.
        await grab("sales")
        box = await row("release").bounding_box()
        await rest(box["x"] + 110, box["y"] + box["height"] + 6)
        await expect(window.locator("[data-drop-hint]")).to_have_text("Move to top level")
        await mouse.up()
        await shows("plan", ".markdown", ".team", "sales", ".release")

        # One whose name is taken there gets a number.
        await space.run(add(plan, "release"))
        await shows("plan", ".markdown", ".team", ".release", "sales", ".release")
        await grab("team")
        await over("sales", 0.1)
        await mouse.up()
        await shows("plan", ".markdown", ".release", "team", "sales", ".release")
        await space.run(Cell.from_path("/sales/release").add_class("other"))
        source = window.locator("[role=treeitem][aria-level]:visible").last
        box = await source.bounding_box()
        await mouse.move(box["x"] + 110, box["y"] + 14)
        await mouse.down()
        await over("plan")
        await mouse.up()
        await shows("plan", ".markdown", ".release", ".release-2", "team", "sales")
    assert "failed" not in space.said.read_text()


async def test_the_end_of_a_long_branch_is_after_what_does_not_show(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    window = await browser.new_page()
    mouse = window.mouse

    async with space:
        await space.run(nuspace.add("nuspace.page", ROOT))
        await space.run(add(ROOT, "many"))
        many = await space.run(nu.Str(Cell.from_path("/many")))
        names = nu.List([f"c{nr}" for nr in range(103)])
        await space.run(nu.ForEachDo(names, lambda name: add(many, name)))
        await window.goto(f"http://127.0.0.1:{space.port}/c/many")
        rows = window.locator("[role=treeitem][aria-level]:visible")
        last, more = rows.filter(has_text="c99"), rows.filter(has_text="Show more")
        page = rows.filter(has=window.get_by_text("page", exact=True))
        await rows.filter(has_text="many").hover()
        await rows.filter(has_text="many").get_by_label("Expand").click()
        await expect(more).to_be_attached()

        # Held near the edge of the sidebar, the tree scrolls under it.
        box = await page.bounding_box()
        await mouse.move(box["x"] + 110, box["y"] + 14)
        await mouse.down()
        side = await window.locator("aside:visible").first.bounding_box()
        y = side["y"] + side["height"] - 45
        await mouse.move(box["x"] + 110, y, steps=5)
        for nudge in range(200):
            if await last.is_visible() and (await last.bounding_box())["y"] < y - 60:
                break
            await mouse.move(box["x"] + 110 + nudge % 2, y)
            await window.wait_for_timeout(50)
        for nudge in range(100):
            box = await last.bounding_box()
            await mouse.move(box["x"] + 130 + nudge % 2, box["y"] + 26)
            if await window.locator("[data-drop-line]").count():
                break
            await window.wait_for_timeout(20)
        await expect(window.locator("[data-drop-hint]")).to_have_text("Move to the end")
        await mouse.up()
        await expect(page).to_have_count(0)
        await more.click()
        await expect(rows.nth(-1)).to_have_text("page")
        assert await space.run(Cell.from_id(many).last_child().name) == "page"
