"""What the stage shows: at once with a click, by the address, and as its Cell changes under it."""

from __future__ import annotations

import pytest
from opened import OpenedSpace
from playwright.async_api import expect

import nu
import nuspace
from nucell.cell import Cell, add
from nucell.run import Runs
from nucell.store import ROOT


pytestmark = pytest.mark.timeout(120)


async def test_the_stage_follows_clicks_the_address_and_its_cell(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it")
    at = f"http://127.0.0.1:{space.port}"
    window = await browser.new_page()
    stage = window.get_by_role("main")
    text = stage.locator(".ProseMirror")
    crumbs = stage.get_by_label("Breadcrumb")
    title = stage.get_by_role("heading", level=1)

    async def page(name):
        (id,) = await space.run(nuspace.add("nuspace.page", ROOT))
        await space.run(Cell.from_id(id).set_name(name))
        await space.run(nuspace.add("nuspace.markdown", id, text=f"This is {name}"))
        return id

    def row(name):
        return window.get_by_role("treeitem").filter(has=window.get_by_text(name, exact=True))

    async def is_at(name):
        await expect(text).to_have_text(f"This is {name}")
        await expect(window).to_have_url(f"{at}/c/{name}")
        await expect(window).to_have_title(name)

    async def runs(id):
        return await space.run(Runs.by_cell(id).count())

    async with space:
        growth, plan, notes = [await page(name) for name in ("growth", "plan", "notes")]
        await space.run(add(ROOT, "folder"))
        await window.goto(at)
        await is_at("growth")

        # In one go, before the server can say anything: the stage is there already.
        shown = await window.evaluate(
            """async (cells) => {
                const shown = [];
                for (const cell of cells) {
                    document.querySelector(`[role=treeitem] a[href="/id/${cell}"]`).click();
                    await Promise.resolve();
                    shown.push(document.querySelector("main header").textContent);
                }
                return shown;
            }""",
            [plan, notes, plan, notes],
        )
        assert shown == ["plan", "notes", "plan", "notes"]
        await is_at("notes")
        await expect(stage.locator("section")).to_have_count(1)

        # Back and Forward, to a Cell that is no Page too.
        await row("folder").click()
        await expect(title).to_have_text("folder")
        await expect(window).to_have_url(f"{at}/c/folder")
        await window.go_back()
        await is_at("notes")
        await window.go_back()
        await expect(text).to_have_text("This is plan")
        await window.go_forward()
        await window.go_forward()
        await expect(title).to_have_text("folder")
        # The row of what shows is no move.
        entries = await window.evaluate("history.length")
        await row("folder").click()
        assert await window.evaluate("history.length") == entries

        # Another query is the same Page, which goes on and stays where it is.
        await row("growth").click()
        await is_at("growth")
        ran = await runs(growth)
        await window.evaluate("document.querySelector('main section').dataset.same = 'yes'")
        await window.evaluate("history.pushState(null, '', '?team=b')")
        await window.evaluate("dispatchEvent(new PopStateEvent('popstate'))")
        await expect(window).to_have_url(f"{at}/c/growth?team=b")
        await row("growth").click()
        await is_at("growth")
        await expect(stage.locator("section[data-same=yes]")).to_have_count(1)
        assert await runs(growth) == ran

        # A Page no more, and one again, in its place.
        await space.run(Cell.from_id(growth).remove_class("page"))
        await expect(title).to_have_text("growth")
        await expect(text).to_have_count(0)
        await space.run(Cell.from_id(growth).add_class("page"))
        await is_at("growth")

        # Taken out, and back.
        nothing = stage.get_by_text("Nothing is at this address")
        await space.run(Cell.from_id(growth).detach())
        await expect(nothing).to_be_visible()
        await expect(crumbs).to_have_count(0)
        await expect(window).to_have_title("nuspace")
        await space.run(Cell.from_id(ROOT).append(growth))
        await is_at("growth")
        await space.run(Cell.from_id(growth).detach())
        await expect(nothing).to_be_visible()
        await stage.get_by_role("link", name="Go home").click()
        await is_at("plan")
        await window.goto(f"{at}/c/nowhere")
        await expect(nothing).to_be_visible()
        await expect(window).to_have_url(f"{at}/c/nowhere")
        assert await space.run(nu.Str(Cell.from_path("/plan"))) == plan
    assert "failed" not in space.said.read_text()
