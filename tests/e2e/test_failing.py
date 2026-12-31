"""What fails says why where it was, and runs again from its menu."""

from __future__ import annotations

import os
import re
import signal

import pytest
from opened import OpenedSpace
from playwright.async_api import expect


pytestmark = pytest.mark.timeout(120)

PID = re.compile(r"^\d+$")

# Each fails while its file is there.
SPECS = """
import os
from pathlib import Path

import nu
import nustd.ui as ui
from nucell.recipe import Recipe
from nucell.spec import Spec
from nuspace.page import made
from nuspace.std.pages import DOC

ROOT = Path(__file__).parent


@nu.host
def Broken():
    return (ROOT / "block").exists()


@nu.host
def Pid():
    return os.getpid()


def report():
    said = ui.TextRef("said")
    broken = nu.IfDo(Broken(), nu.raise_(ValueError, "no such column"))
    return said.set("Drawn") >> broken >> said.set(nu.str(Pid())) >> nu.Park()


def growth():
    if (ROOT / "page").exists():
        raise ValueError("no such table")
    return DOC.body()


def add_report():
    return made("report", cls=["block"], spec="space.report", version="1")


def add_growth():
    return made("growth", cls=["page", "mp-proc"], spec="space.growth", version="1")


SPECS = (Spec("report", "1", report), Spec("growth", "1", growth))
RECIPES = (
    Recipe("report", "A report.", add_report, {"title": "Report", "is_block": True}),
    Recipe("growth", "Its page.", add_growth, {"title": "Growth", "is_page": True}),
)
"""


async def test_what_fails_says_why_and_runs_again_from_its_menu(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it", SPECS)
    block, page = (space.root / "specs" / name for name in ("block", "page"))
    block.touch()
    page.touch()
    window = await browser.new_page()
    rows = window.locator("[data-block]:visible")
    line = window.get_by_placeholder("Write, or press / for blocks").locator("visible=true")
    why = window.get_by_role("alert")

    async def restart():
        await window.get_by_role("menuitem", name="Restart").click()

    async def restart_page():
        await window.get_by_role("button", name="Menu", exact=True).click()
        await restart()

    async def restart_report():
        await rows.nth(1).hover()
        await rows.nth(1).get_by_role("button", name="Block options").click()
        await restart()

    async with space:
        await window.goto(f"http://127.0.0.1:{space.port}")
        await window.get_by_role("button", name="Add a page").first.click()
        await window.keyboard.type("Growth")
        await expect(window.get_by_role("option")).to_have_count(1)
        await window.keyboard.press("Enter")
        await expect(why).to_contain_text("This page failed")
        await expect(why).to_contain_text("no such table")
        await expect(window).to_have_title("growth")
        page.unlink()
        await restart_page()
        await expect(line).to_be_visible()
        await expect(why).to_have_count(0)

        await line.click()
        await window.keyboard.type("Numbers")
        await expect(rows.locator(".ProseMirror")).to_be_focused()
        await window.keyboard.press("Control+Enter")
        await window.keyboard.type("/report")
        await expect(window.get_by_role("option")).to_have_count(1)
        await window.keyboard.press("Enter")
        await expect(why).to_contain_text("This block failed")
        await expect(why).to_contain_text("no such column")
        # In place of what it drew, and the others go on.
        await expect(rows.nth(1)).not_to_contain_text("Drawn")
        await expect(rows.nth(0)).to_have_text("Numbers")
        block.unlink()
        await restart_report()
        await expect(rows.nth(1)).to_have_text(PID)
        await expect(why).to_have_count(0)

        # The process of the Page dies, with its Blocks.
        os.kill(int(await rows.nth(1).inner_text()), signal.SIGKILL)
        await expect(why).to_contain_text("This page failed")
        await expect(window.get_by_label("Breadcrumb")).to_have_text("growth")
        await window.get_by_role("button", name="Restart").click()
        await expect(rows).to_have_text(["Numbers", PID])
        await expect(why).to_have_count(0)
