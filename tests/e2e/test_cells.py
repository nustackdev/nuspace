"""Cells that are no Pages: in the tree, on the stage, and the dot that says how they run."""

from __future__ import annotations

import re

import pytest
from opened import OpenedSpace
from playwright.async_api import expect

import nu
import nuspace
from nucell.cell import Cell, add
from nucell.store import ROOT
from nucell_std.sys.ctl import start


pytestmark = pytest.mark.timeout(120)

# It goes until its file is there, and fails then.
SPECS = """
from pathlib import Path

import nu
from nucell.spec import Spec


@nu.host
def Over():
    return (Path(__file__).parent / "over").exists()


def report():
    over = nu.WhileDo(nu.Not(Over()), nu.Delay(0.1))
    return over >> nu.raise_(ValueError, "no such column")


SPECS = (Spec("report", "1", report),)
RECIPES = ()
"""


async def test_the_tree_down_to_a_block_and_a_cell_as_it_is(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it", SPECS)
    at = f"http://127.0.0.1:{space.port}"
    window = await browser.new_page()
    stage = window.get_by_role("main")
    title = stage.get_by_role("heading", level=1)

    def row(name):
        return window.get_by_role("treeitem").filter(has=window.get_by_text(name, exact=True))

    async def unfold(name):
        await row(name).hover()
        await row(name).get_by_label("Expand").click()

    async with space:
        jobs = Cell.from_path("/jobs")
        await space.run(add(ROOT, "jobs", cls=["team"], attributes={"owner": "Ada"}))
        await space.run(
            add(jobs, "report", spec="space.report", version="1")
            >> add(jobs, "gone", spec="gone.away", version="7", args="args = {'days': 3}")
        )
        (page,) = await space.run(nuspace.add("nuspace.page", nu.Str(jobs)))
        await space.run(nuspace.add("nuspace.markdown", page, text="Hello there"))
        many = nu.ForRangeDo(0, 130, lambda nr: add(jobs / "gone", nu.Str("day-") + nu.str(nr)))
        await space.run(many)

        # Down to a Block, by mouse. What isn't a Page has nothing to add with.
        await window.goto(at)
        await unfold("jobs")
        await unfold("page")
        await expect(row("markdown")).to_be_visible()
        await expect(row("jobs").get_by_role("button")).to_have_count(1)
        await expect(row("markdown").get_by_role("button")).to_have_count(0)

        await row("jobs").click()
        await expect(title).to_have_text("jobs")
        await expect(window).to_have_url(f"{at}/c/jobs")
        await expect(window).to_have_title("jobs")
        await expect(stage).to_contain_text("Ada")
        children = stage.get_by_label("Children").get_by_role("link")
        await expect(children).to_have_text(
            [re.compile("^report"), re.compile("^gone"), re.compile("^page")]
        )

        # To a child whose Spec nobody has, with more in it than shows.
        await children.nth(1).click()
        await expect(title).to_have_text("gone")
        await expect(stage).to_contain_text("gone.away 7")
        await expect(stage).to_contain_text("'days': 3")
        await expect(children).to_have_count(100)
        await stage.get_by_role("button", name="Show more").click()
        await expect(children).to_have_count(130)
        await expect(stage.get_by_role("button", name="Show more")).to_have_count(0)

        # Up by the crumb, to a Page, and back.
        await stage.get_by_label("Breadcrumb").get_by_role("link", name="jobs").click()
        await expect(title).to_have_text("jobs")
        # Until the address is spelled out, a move that comes in between can be lost.
        await expect(window).to_have_url(f"{at}/c/jobs")
        await children.last.click()
        await expect(stage.locator(".ProseMirror")).to_have_text("Hello there")
        await expect(title).to_have_count(0)
        await window.go_back()
        await expect(title).to_have_text("jobs")
        # A Block opens as what it is.
        await row("markdown").click()
        await expect(stage).to_contain_text("nuspace.markdown")

        # The dot, wherever the Cell shows.
        await row("jobs").click()
        for shows in (row("report"), children.first):
            await expect(shows.get_by_role("img", name=re.compile("Running|Failed"))).to_have_count(
                0
            )
        await space.run(start(jobs / "report", again="never"))
        for shows in (row("report"), children.first):
            await expect(shows.get_by_role("img", name="Running since")).to_be_visible()
        (space.root / "specs/over").touch()
        for shows in (row("report"), children.first):
            await expect(shows.get_by_role("img", name="Failed at")).to_be_visible()
        await children.first.click()
        await expect(stage.get_by_role("alert")).to_contain_text("no such column")
