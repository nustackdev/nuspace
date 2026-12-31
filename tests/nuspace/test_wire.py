"""A space from the command line, and windows that speak the frames: addresses, the sidebar, its own Specs."""

from __future__ import annotations

import asyncio
import os
import signal

import pytest
from opened import OpenedSpace
from window import VIEWERS, Window, until

import nu
import nuspace
import nustd.kv as kv
from nucell.cell import Cell, add
from nucell.run import Runs
from nucell.store import ROOT
from nucell_std.state import state
from nuspace.page.params import Opened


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


def where(label: nu.StrArg = ""):
    "``label`` is not used."
    return made(nu.Str("in-") + nu.str(Pid()) + "-", cls=["block"], spec="space.pid", version="1")


def fails():
    return nu.raise_(ValueError, "no such file")


SPECS = (Spec("pid", "1", pid), Spec("never", "1", never))
RECIPES = (
    Recipe("pid", "Says its process.", lambda: block("pid"), {"title": "Pid", "is_block": True}),
    # As a menu was named before.
    Recipe("never", "It never builds.", lambda: block("never"), {"menu": "block"}),
    Recipe("light", "Added here.", where, {"is_block": True, "is_page": True, "group": "odd"}),
    Recipe("heavy", "Added elsewhere.", where, {"is_block": True, "is_heavy": True}),
    Recipe("fails", "Fails elsewhere.", fails, {"is_block": True, "is_heavy": True}),
    Recipe("hidden", "In no menu.", where, {"title": "Hidden"}),
    # Only ``True`` counts, and what is said now goes before the old way.
    Recipe("wrong", "In no menu.", where, {"is_page": "no", "is_block": 1}),
    Recipe("either", "On a Page.", where, {"menu": "page", "is_block": True, "is_heavy": "no"}),
    # Not a Recipe anybody can use, and the others are offered as ever.
    Recipe("broken", "In no menu.", where, None),
)
"""

#: The Blocks beside prose, in the order of the menu.
BLOCKS = (
    *("table", "image", "video", "audio", "file", "gallery", "camera", "mic"),
    *("text_input", "number_input", "slider", "switch", "checkbox", "select"),
    *("date_picker", "ticker", "password", "converter"),
)


CELLS = ("cells",)

#: How a Page looks that has no icon of its own.
PAGE = {"icon": "", "kind": "page", "spec": "nuspace.page"}


def opened(page):
    """The params that ``page`` is open with in the first window."""
    return kv.atomic(state(Opened, Cell.from_path("/web/tabs/testing1")).pages[page])


def listed(window, id):
    """The children of ``id`` that the window lists, ``None`` when it lists none of them."""
    return (window.tree.get(CELLS, {}).get(f"in/{id}") or {}).get("cells")


async def shown(window, page):
    """The path of the PageRun of ``page``, once it says its rows, and is alone."""

    def there():
        path = window.run_of(page)
        open_ = [at for at, node in window.tree.items() if at[:-1] == ("pages",) and "cell" in node]
        return open_ == [path] and "arrangement.rows" in window.tree[path] and path

    return await until(there, f"the Page {page}")


async def ask(window, path, event, **fields):
    """Ask for something new, and return the answer."""
    token = f"t{len(window.commands)}"
    await window.says(path, event, token=token, **fields)
    said = await until(lambda: [c for c in window.commands if c.get("token") == token])
    return said[0]


async def add_page(window, parent=ROOT):
    said = await ask(window, ("sidebar",), "page.add", recipe="nuspace.page", parent=parent)
    assert not said["error"]
    return said["page"]


async def test_a_new_space_fills_up_and_is_there_again(tmp_path):
    space = OpenedSpace(tmp_path / "it")
    async with space:
        async with Window(space.port) as window:
            found = {"op": "address.found", "ref": VIEWERS, "address": "/", "cell": ""}
            await until(lambda: found in window.commands)
            menu = window.tree[("menu",)]["recipes"]
            assert [(r["id"], r["is_page"], r["is_block"], r["writes"]) for r in menu] == [
                ("nuspace.page", True, False, ""),
                ("nuspace.board", True, False, ""),
                ("nuspace.list", True, False, ""),
                ("nuspace.markdown", False, True, "prose"),
                *((f"nuspace.{name}", False, True, "") for name in BLOCKS),
            ]
            page = await add_page(window)
            await window.go(f"/id/{page}")
            at = await shown(window, page)
            text = await ask(window, at, "membership.add", recipe="nuspace.markdown", at={})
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
    assert "failed" not in space.said.read_text()


async def test_an_address_opens_its_page_and_the_branches_above(tmp_path):
    async with OpenedSpace(tmp_path / "it") as space:
        # A Page with nothing to run would never show, so it is none.
        await space.run(add(ROOT, "folder", cls=["page"]))
        (top,) = await space.run(nuspace.add("nuspace.page", ROOT))
        async with Window(space.port, "testing2") as window:
            await shown(window, top)
        (middle,) = await space.run(nuspace.add("nuspace.page", top))
        (deep,) = await space.run(nuspace.add("nuspace.page", middle))
        await space.run(Cell.from_id(middle).set_name("q3"))
        async with Window(space.port, address="/c/page/q3/page?team=a#top") as window:
            side = ("sidebar",)
            at = await shown(window, deep)
            assert await space.run(opened(deep)) == {"team": "a"}
            assert window.tree[at]["trail"] == [
                {"id": top, "name": "page", **PAGE},
                {"id": middle, "name": "q3", **PAGE},
            ]
            await until(
                lambda: sorted(window.tree[side].get("unfolded", [])) == sorted([top, middle])
            )
            await until(lambda: listed(window, middle) == [deep])
            await space.run(Cell.from_id(top).set_name("plan"))
            await until(lambda: window.tree[at]["trail"][0]["name"] == "plan")
            await until(lambda: window.tree[CELLS][f"cell/{top}"]["name"] == "plan")

            await window.go("/c/plan/Nope!")
            none = {"op": "address.found", "ref": VIEWERS, "address": "/c/plan/Nope!", "cell": ""}
            await until(lambda: none in window.commands)
            await until(lambda: at not in window.tree)
            # Nor is anything at a path from before the rename, or at an id with an @.
            for nowhere in ("/c/page/q3/page", f"/c/@{top}"):
                await window.go(nowhere)
                none = {"op": "address.found", "ref": VIEWERS, "address": nowhere, "cell": ""}
                await until(lambda none=none: none in window.commands)
            await window.go(f"/id/{top}?team=b")
            await shown(window, top)

            # What is folded stays so when the window comes back to its Page.
            await window.says(side, "cell.fold", cell=top, open=False)
            await until(lambda: window.tree[CELLS][f"in/{top}"] is None)
        async with Window(space.port, address="/c/plan?team=b") as window:
            await shown(window, top)
            await until(lambda: window.tree[side].get("unfolded") == [middle])
            assert f"in/{top}" not in window.tree[CELLS]


async def test_the_sidebar_follows_the_space(tmp_path):
    async with OpenedSpace(tmp_path / "it") as space, Window(space.port) as window:
        side = ("sidebar",)

        async def lists(id, *pages):
            await until(lambda: listed(window, id) == list(pages))

        first = await add_page(window)
        (second,) = await space.run(nuspace.add("nuspace.page", ROOT))
        of_nucell = [await space.run(nu.Str(Cell.from_path(path))) for path in ("/sys", "/web")]
        await lists(ROOT, *of_nucell, first, second)
        page = {"name": "page-2", **PAGE, "inside": False}
        await until(lambda: window.tree[CELLS].get(f"cell/{second}") == page)
        for _ in range(2):
            await window.says(side, "cell.fold", cell=first, open=True)
        inner = await add_page(window, first)
        await lists(first, inner)
        await space.run(Cell.from_id(first).before(second))
        await lists(ROOT, *of_nucell, second, first)
        # What is no Page is there all the same.
        await space.run(Cell.from_id(second).set_class([]))
        await until(lambda: window.tree[CELLS][f"cell/{second}"]["kind"] == "cell")
        await space.run(Cell.from_id(second).detach())
        await lists(ROOT, *of_nucell, first)
        await space.run(Cell.from_id(first).set_attribute("icon", "emoji:x"))
        await until(lambda: window.tree[CELLS][f"cell/{first}"]["icon"] == "emoji:x")
        assert window.tree[side]["unfolded"] == [first]

        wrong = {"recipe": "nuspace.nope", "parent": ROOT}
        assert "no Recipe nope" in (await ask(window, side, "page.add", **wrong))["error"]
        # What is nowhere is no reason to end.
        await window.says(side, "cell.fold", cell="nope", open=True)
        await add_page(window, first)
        await until(lambda: len(listed(window, first)) == 2)


async def test_its_own_specs_run_in_the_process_of_the_page_and_again_when_asked(tmp_path):
    async with OpenedSpace(tmp_path / "it", SPECS) as space, Window(space.port) as window:
        page = await add_page(window)
        await window.go(f"/id/{page}")
        at = await shown(window, page)
        block = (await ask(window, at, "membership.add", recipe="space.pid", at={}))["block"]
        never = (
            await ask(window, at, "membership.add", recipe="space.never", at={"after": block})
        )["block"]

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


async def test_a_recipe_says_which_menu_offers_it_and_whether_it_is_heavy(tmp_path):
    async with OpenedSpace(tmp_path / "it", SPECS) as space, Window(space.port) as window:
        menu = await until(lambda: window.tree.get(("menu",), {}).get("recipes"))
        own = {r["id"]: (r["is_page"], r["is_block"]) for r in menu if r["id"].startswith("space.")}
        assert own == {
            "space.pid": (False, True),
            "space.never": (False, True),
            "space.light": (True, True),
            "space.heavy": (False, True),
            "space.fails": (False, True),
            "space.either": (False, True),
        }
        (light,) = [r for r in menu if r["id"] == "space.light"]
        assert (light["group"], light["docs"]) == ("odd", "``label`` is not used.")
        label = {"name": "label", "type": "str", "default": "''", "required": False}
        assert light["args"] == [label]
        groups = {r["group"] for r in menu if r["id"].startswith("nuspace.") and r["is_block"]}
        assert groups == {"text", "data", "media", "inputs", "tools"}
        assert "left out the Recipe space.broken" in space.said.read_text()
        page = await add_page(window)
        await window.go(f"/id/{page}")
        at = await shown(window, page)

        async def adder(path, event, kind, recipe, **where):
            """The process that ran the Recipe, which its name says."""
            added = (await ask(window, path, event, recipe=recipe, **where))[kind]
            return (await space.run(nu.Str(Cell.from_id(added).name))).split("-")[1]

        in_sidebar = ("sidebar",), "page.add", "page"
        on_page = at, "membership.add", "block"
        for asked, where in ((in_sidebar, {"parent": page}), (on_page, {"at": {}})):
            light = await adder(*asked, "space.light", **where)
            assert await adder(*asked, "space.light", **where) == light
            assert await adder(*asked, "space.either", **where) == light
            assert await adder(*asked, "space.heavy", **where) != light
            path, event, kind = asked
            said = await ask(window, path, event, recipe="space.fails", **where)
            assert said[kind] == ""
            assert "no such file" in said["error"]
        assert len(await space.run(Cell.from_id(page).children().to_list())) == 8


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
