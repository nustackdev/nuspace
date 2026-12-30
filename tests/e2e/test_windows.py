"""Windows side by side: one text in all of them, and to each its own Page, params and address."""

from __future__ import annotations

import pytest
from opened import OpenedSpace
from playwright.async_api import expect

import nu
import nuspace
from nucell.cell import Cell
from nucell.store import ROOT
from nuspace.page import made, put


pytestmark = pytest.mark.timeout(120)

SPECS = """
import nu
import nustd.ui as ui
from nucell.spec import Spec
from nuspace.page import on_params, params


def team():
    return nu.Reconcile(on_params(), ui.TextRef("team").set(params().get_item("team", "all")))


SPECS = (Spec("team", "1", team),)
RECIPES = ()
"""


async def test_windows_share_the_text_and_keep_their_own_page(tmp_path, browser):
    space = OpenedSpace(tmp_path / "it", SPECS)
    at = f"http://127.0.0.1:{space.port}"
    window, other = await browser.new_page(), await browser.new_page()

    async def shows(window, *texts):
        await expect(window.locator("[data-block]:visible")).to_have_text(list(texts))

    async def writes(window, text):
        await window.bring_to_front()
        await window.locator(".ProseMirror").click()
        await window.keyboard.press("End")
        await window.keyboard.type(text)

    async with space:
        (growth,) = await space.run(nuspace.add("nuspace.page", ROOT))
        (plan,) = await space.run(nuspace.add("nuspace.page", ROOT))
        await space.run(nuspace.add("nuspace.markdown", growth, text="Hi"))
        team = made("team", cls=["block"], spec="space.team", version="1")
        await space.run(nu.let(lambda ids: put(ids, growth), ids=team))
        await space.run(nuspace.add("nuspace.markdown", plan, text="Next"))
        await space.run(Cell.from_id(growth).set_name("growth"))
        await space.run(Cell.from_id(plan).set_name("plan"))

        # One text, written from both sides, and params that are not shared.
        await window.goto(f"{at}/c/growth?team=a")
        await other.goto(f"{at}/c/growth")
        await shows(window, "Hi", "a")
        await shows(other, "Hi", "all")
        await writes(window, " there")
        await shows(other, "Hi there", "all")
        await writes(other, ", you")
        await shows(window, "Hi there, you", "a")
        await window.evaluate("history.pushState(null, '', '?team=b')")
        await window.evaluate("dispatchEvent(new PopStateEvent('popstate'))")
        await shows(window, "Hi there, you", "b")
        await window.go_back()
        await shows(window, "Hi there, you", "a")

        # The title and the address follow the Page.
        await expect(other).to_have_title("growth")
        await other.locator("[data-row-cell]", has_text="plan").click()
        await expect(other).to_have_title("plan")
        await expect(other).to_have_url(f"{at}/c/plan")
        await shows(other, "Next")
        await space.run(Cell.from_id(plan).set_name("next"))
        await expect(other).to_have_title("next")
        await expect(other).to_have_url(f"{at}/c/next")
        await expect(window).to_have_title("growth")

    # What is typed while nobody is there to keep it.
    await writes(other, "!")
    lost = other.get_by_text("Offline", exact=True)
    await expect(lost).to_be_visible()

    async with space:
        # Both are back by themselves.
        await expect(lost).to_have_count(0)
        for each, own in ((window, "growth?team=a"), (other, "next")):
            await expect(each.get_by_role("status", name="Connected")).to_be_visible()
            await expect(each).to_have_url(f"{at}/c/{own}")
        await shows(window, "Hi there, you", "a")
        await shows(other, "Next")
        # Each knows its own Page without an address, and what it was opened with.
        await window.goto(at)
        await other.goto(at)
        await expect(window).to_have_url(f"{at}/c/growth?team=a")
        await expect(other).to_have_url(f"{at}/c/next")
        # An address from before the rename leads there still.
        await other.goto(f"{at}/c/plan")
        await shows(other, "Next")
        await expect(other).to_have_url(f"{at}/c/next")
    assert "failed" not in space.said.read_text()
