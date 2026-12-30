"""The Blocks of a Page on the screen: how they sit, and dragging them by their grip.

``at`` is where the Page is: the window when it shows only one, else what is around it.
"""

from __future__ import annotations

import asyncio
import re

from playwright.async_api import Page, expect

import nuspace
from nucell.store import ROOT


__all__ = [
    "add_page",
    "body",
    "drag",
    "grab",
    "only",
    "open_page",
    "row",
    "select",
    "shows",
    "until_right",
]

#: The Blocks of the Page by their texts, a strip as its columns.
ROWS = """(page) => [...page.querySelectorAll("[data-layout-row]")].map((row) => {
    const text = (it) => it.innerText.replace(/\\s+/g, "")
    const texts = (at) => [...at.querySelectorAll("[data-block]")]
        .filter((it) => !it.hidden).map(text)
    return row.dataset.block ? text(row)
        : [...row.querySelectorAll("[data-layout-column]")].map(texts)
})"""


async def add_page(space, *texts, recipe="nuspace.page", parent=ROOT):
    """A new Page with a Block of each text, by their ids."""
    (page,) = await space.run(nuspace.add(recipe, parent))
    ids = [(await space.run(nuspace.add("nuspace.markdown", page, text=it)))[0] for it in texts]
    return page, ids


async def open_page(space, window, *texts, recipe="nuspace.page"):
    """The same, and it shows in the window."""
    page, ids = await add_page(space, *texts, recipe=recipe)
    await window.goto(f"http://127.0.0.1:{space.port}/id/{page}")
    await expect(window.locator("[data-block] .ProseMirror")).to_have_count(len(texts))
    return page, ids


async def until_right(ask, right):
    """Ask until the answer is right, and return it."""
    answer = None
    try:
        async with asyncio.timeout(20):
            while not right(answer := await ask()):
                await asyncio.sleep(0.05)
    except TimeoutError:
        raise AssertionError(f"it was {answer}") from None
    return answer


async def shows(at, *rows):
    """Wait until these are its rows."""
    page = at.locator("[data-page]")
    await until_right(lambda: page.evaluate(ROWS), lambda seen: seen == list(rows))


def only(text):
    """These letters, with any space between them."""
    return re.compile("^" + r"\s*".join(text) + "$")


def row(at, text):
    """The Block with this text."""
    return at.locator("[data-block]", has_text=only(text))


def body(at, text):
    """What it draws, without its gutters."""
    return row(at, text).locator("[data-block-body]")


async def select(at, block):
    """Have the Block with this text selected, by its menu."""
    window = at if isinstance(at, Page) else at.page
    await row(at, block).hover()
    await row(at, block).get_by_role("button", name="Block options").click()
    await expect(window.get_by_role("menu")).to_be_visible()
    await window.keyboard.press("Escape")
    await expect(window.get_by_role("menu")).to_have_count(0)


async def _place(it):
    """Where it is, once it moves no more, as a desk does that scrolls to what it shows."""
    box, same = None, 0
    while same < 4:
        now = await it.bounding_box()
        box, same = now, same + 1 if now == box else 0
        await asyncio.sleep(0.03)
    return box


async def grab(at, block):
    """Press on the grip of the Block with this text, and begin to drag."""
    mouse = at.mouse if isinstance(at, Page) else at.page.mouse
    await row(at, block).hover()
    grip = row(at, block).get_by_role("button", name="Block options")
    box = await _place(grip)
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    await mouse.move(x, y)
    await mouse.down()
    await mouse.move(x + 8, y + 8)


async def drag(at, block, to, across=0.5, down=0.5, onto=None):
    """Drag a Block onto another one, that far across it and down. ``onto`` is where the Page of that one is."""
    mouse = at.mouse if isinstance(at, Page) else at.page.mouse
    await grab(at, block)
    # Held, as its text is another one with the mark on it.
    target = await body(onto or at, to).element_handle()
    for _ in range(2):
        box = await _place(target)
        there = box["x"] + box["width"] * across, box["y"] + box["height"] * down
        await mouse.move(*there, steps=6)
