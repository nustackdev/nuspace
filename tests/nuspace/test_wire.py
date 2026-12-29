"""A space from the command line, and windows that speak the frames: addresses, the sidebar, its own Specs."""

from __future__ import annotations

import asyncio
import os
import signal

import pytest
from opened import OpenedSpace
from window import Window, until

import nu
import nuspace
import nustd.kv as kv
from nucell.cell import Cell, add
from nucell.run import Runs
from nucell.store import ROOT


pytestmark = pytest.mark.timeout(60)

SPECS = """
import os

import nu
import nustd.ui as ui
from nucell.recipe import Recipe
from nucell.spec import Spec
from nuspace.page import made


@nu.host
def Pid():
    return os.getpid()


def pid():
    return ui.boot(ui.TextRef("pid")) >> ui.TextRef("pid").set(nu.str(Pid())) >> nu.Park()


def never():
    raise ValueError("no such column")


def block(name):
    return made(name, cls=["block"], spec=f"space.{name}", version="1")


SPECS = (Spec("pid", "1", pid), Spec("never", "1", never))
RECIPES = (
    Recipe("pid", "Says its process.", lambda: block("pid"), {"title": "Pid", "menu": "block"}),
    Recipe("never", "It never builds.", lambda: block("never"), {"menu": "block"}),
)
"""

#: The Blocks beside prose, in the order of the menu.
BLOCKS = (
    *("table", "image", "video", "audio", "file", "gallery", "camera", "mic"),
    *("text_input", "number_input", "slider", "switch", "checkbox", "select"),
    *("date_picker", "ticker", "password", "converter"),
)


async def shown(window, page):
    """The path of the PageRun of ``page``, once it fills the stage, says its rows, and is alone."""

    def there():
        path = window.run_of(page)
        open_ = [at for at, node in window.tree.items() if at[:-1] == ("pages",) and "cell" in node]
        return (
            window.tree.get(("solo",)) == {"_": "Solo", "page": page, "missing": ""}
            and open_ == [path]
            and "arrangement.rows" in window.tree[path]
            and path
        )

    return await until(there, f"the Page {page}")


async def ask(window, path, event, **fields):
    """Ask for something new, and return the answer."""
    token = f"t{len(window.commands)}"
    await window.says(path, event, token=token, **fields)
    said = await until(lambda: [c for c in window.commands if c["token"] == token])
    return said[0]


async def add_page(window, parent=ROOT):
    said = await ask(window, ("sidebar",), "page.add", recipe="nuspace.page", parent=parent)
    assert not said["error"]
    return said["page"]


async def test_a_new_space_fills_up_and_is_there_again(tmp_path):
    space = OpenedSpace(tmp_path / "it")
    async with space:
        async with Window(space.port) as window:
            await until(lambda: window.tree.get(("solo",), {}).get("page") == "")
            assert window.tree[("solo",)]["missing"] == ""
            menu = window.tree[("menu",)]["recipes"]
            assert [(r["id"], r["menu"], r["writes"]) for r in menu] == [
                ("nuspace.page", "page", ""),
                ("nuspace.markdown", "block", "prose"),
                *((f"nuspace.{name}", "block", "") for name in BLOCKS),
            ]
            page = await add_page(window)
            await window.go(f"/c/@{page}")
            at = await shown(window, page)
            await until(lambda: window.address == "/c/page")
            text = await ask(window, at, "membership.add", recipe="nuspace.markdown", after=None)
            path = await until(lambda: window.run_of(text["block"], at))
            await window.says((*path, "text"), "change", value="hi")
        async with Window(space.port, address="/c/page") as window:
            at = await shown(window, page)
            path = await until(lambda: window.run_of(text["block"], at))
            await until(lambda: window.drawn(path) == {"text": "hi"})
    async with space, Window(space.port) as window:
        await shown(window, page)
        # Another window has nothing of it but the first Page.
        async with Window(space.port, "testing2") as other:
            await shown(other, page)
            assert other.address == "/c/page"
    assert "failed" not in space.said.read_text()


async def test_an_address_opens_its_page_and_the_branches_above(tmp_path):
    async with OpenedSpace(tmp_path / "it") as space:
        # A Page with nothing to run would never show, so it is as if it weren't there.
        await space.run(add(ROOT, "folder", cls=["page"]))
        (top,) = await space.run(nuspace.add("nuspace.page", ROOT))
        async with Window(space.port, "testing2") as window:
            await shown(window, top)
            await window.go("/c/folder")
            await until(lambda: window.tree[("solo",)]["missing"] == "/c/folder")
        (middle,) = await space.run(nuspace.add("nuspace.page", top))
        (deep,) = await space.run(nuspace.add("nuspace.page", middle))
        await space.run(Cell.from_id(middle).set_name("q3"))
        async with Window(space.port, address="/c/page/q3/page?team=a#top") as window:
            side = ("sidebar",)
            at = await shown(window, deep)
            assert window.address == "/c/page/q3/page?team=a#top"
            assert window.tree[at]["trail"] == [
                {"id": top, "name": "page", "icon": ""},
                {"id": middle, "name": "q3", "icon": ""},
            ]
            await until(
                lambda: sorted(window.tree[side].get("unfolded", [])) == sorted([top, middle])
            )
            await until(lambda: window.tree[side].get(f"in/{middle}") == [deep])
            await space.run(Cell.from_id(top).set_name("plan"))
            await until(lambda: window.tree[at]["trail"][0]["name"] == "plan")
            await until(lambda: window.tree[side][f"page/{top}"]["name"] == "plan")

            await window.go("/c/plan/Nope!")
            await until(lambda: window.tree[("solo",)]["missing"] == "/c/plan/Nope!")
            assert window.run_of(deep) == at
            await window.go(f"/c/@{top}?team=b")
            await shown(window, top)
            await until(lambda: window.address == "/c/plan?team=b")

            # What is folded stays so when the window comes back to its Page.
            await window.says(side, "page.fold", page=top, open=False)
            await until(lambda: window.tree[side][f"in/{top}"] is None)
        async with Window(space.port, address="/c/plan?team=b") as window:
            await shown(window, top)
            await until(lambda: window.tree[side].get("unfolded") == [middle])
            assert f"in/{top}" not in window.tree[side]


async def test_the_sidebar_follows_the_space(tmp_path):
    async with OpenedSpace(tmp_path / "it") as space, Window(space.port) as window:
        side = ("sidebar",)

        async def lists(id, *pages):
            await until(lambda: window.tree.get(side, {}).get(f"in/{id}") == list(pages))

        first = await add_page(window)
        (second,) = await space.run(nuspace.add("nuspace.page", ROOT))
        await lists(ROOT, first, second)
        assert window.tree[side][f"page/{second}"] == {"name": "page-2", "icon": ""}
        for _ in range(2):
            await window.says(side, "page.fold", page=first, open=True)
        inner = await add_page(window, first)
        await lists(first, inner)
        await space.run(Cell.from_id(first).before(second))
        await lists(ROOT, second, first)
        await space.run(Cell.from_id(second).set_class([]))
        await lists(ROOT, first)
        await space.run(Cell.from_id(first).set_attribute("icon", "emoji:x"))
        await until(lambda: window.tree[side][f"page/{first}"]["icon"] == "emoji:x")
        assert window.tree[side]["unfolded"] == [first]

        wrong = {"recipe": "nuspace.nope", "parent": ROOT}
        assert "no Recipe nope" in (await ask(window, side, "page.add", **wrong))["error"]
        # What is nowhere is no reason to end.
        await window.says(side, "page.fold", page="nope", open=True)
        await add_page(window, first)
        await until(lambda: len(window.tree[side][f"in/{first}"]) == 2)


async def test_its_own_specs_run_in_the_process_of_the_page_and_again_when_asked(tmp_path):
    async with OpenedSpace(tmp_path / "it", SPECS) as space, Window(space.port) as window:
        page = await add_page(window)
        await window.go(f"/c/@{page}")
        at = await shown(window, page)
        assert "space.pid" in [recipe["id"] for recipe in window.tree[("menu",)]["recipes"]]
        block = (await ask(window, at, "membership.add", recipe="space.pid", after=None))["block"]
        never = (await ask(window, at, "membership.add", recipe="space.never", after=block))[
            "block"
        ]

        async def pid(at):
            path = await until(
                lambda: (p := window.run_of(block, at)) and window.drawn(p).get("pid") and p
            )
            return int(window.drawn(path)["pid"])

        async def failed(at):
            return await until(
                lambda: (
                    (p := window.run_of(never, at))
                    and "no such column" in window.tree[p]["error"]
                    and p
                )
            )

        path = await failed(at)
        await window.says(at, "block.restart", block=never)
        await until(lambda: window.run_of(never, at) not in (path, None))
        mine = await pid(at)
        assert mine != space.pid
        os.kill(mine, signal.SIGKILL)
        await until(lambda: window.tree.get(at, {}).get("state") == "failed")
        assert window.tree[at]["name"] == "page"
        await window.says(("pages",), "page.restart", page=page)
        at = await shown(window, page)
        assert await pid(at) != mine
        await failed(at)
        # Who runs the space hears it too.
        assert "/page failed:" in space.said.read_text()
        name = await space.run(nu.Str(Cell.from_id(never).path()))
        assert f"{name} failed:" in space.said.read_text()


async def test_a_window_that_leaves_while_its_page_opens_is_no_failure(tmp_path):
    async with OpenedSpace(tmp_path / "it") as space:
        (page,) = await space.run(nuspace.add("nuspace.page", ROOT))

        def block(nr):
            content = {"spec": "nuspace.markdown", "version": "0.1.0"}
            return add(page, nu.Str("b") + nu.str(nr), cls=["block"], **content)

        await space.run(kv.atomic(nu.ForRangeDo(0, 80, block)))

        async def runs(state):
            return await space.run(Runs.by_state(state).map(lambda run: run.cell.path()).to_list())

        for nr in range(3):
            async with Window(space.port) as window:
                await shown(window, page)
                await asyncio.sleep(nr / 10)
        # All that ran for the windows is over, and none of it failed.
        while [path for path in await runs("going") if path.startswith(("/page", "/web/"))]:
            await asyncio.sleep(0.1)
        assert await runs("cancelled")
        assert await runs("failed") == []
    said = space.said.read_text()
    assert "failed" not in said
    assert "could not do it" not in said
