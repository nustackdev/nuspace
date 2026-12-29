"""Any Cell in a window: shown as it is, listed a page at a time, and how its last Run does."""

from __future__ import annotations

import contextlib
import os
import signal

import pytest
from opened import OpenedSpace
from websockets.exceptions import ConnectionClosedError
from window import Window, until

import nu
import nuspace
import nustd.kv as kv
from nucell.cell import Cell, add
from nucell.run import Runs, begin, end
from nucell.store import ROOT
from nucell_std.sys.ctl import start


pytestmark = pytest.mark.timeout(60)

SPECS = """
import nu
from nucell.spec import Spec


def broken():
    raise ValueError("no such column")


SPECS = (Spec("waits", "1", nu.Park), Spec("broken", "1", broken), Spec("ends", "1", nu.Noop))
RECIPES = ()
"""

CELLS = ("cells",)


class Made(nu.Shape):
    id = nu.StrRef.slot()


async def made(space, parent, name, **what):
    """The id of a new Cell."""
    await space.run(add(parent, name, **what))
    return await space.run(nu.Str(Cell.from_id(parent) / name))


async def began(space, cell):
    """The id of a new Run, that only is written down."""
    body = begin(cell, into=Made.id)
    return await space.run(nu.let(Made, nu.let(lambda _: Made.id, _=body), id=""))


async def itself(window, cell):
    """What the window says of ``cell``, once it fills the stage as it is, and no Page is open."""

    def there():
        pages = [at for at in window.tree if at[:-1] == ("pages",)]
        solo = {"_": "Solo", "cell": cell, "missing": ""}
        return window.tree.get(("solo",)) == solo and not pages and "name" in at()

    def at():
        return window.tree.get((*CELLS, cell), {})

    await until(there, f"the Cell {cell}")
    return at()


async def as_page(window, cell):
    """The same for one that runs."""

    def there():
        at = window.run_of(cell)
        return at and "arrangement.rows" in window.tree[at] and (*CELLS, cell) not in window.tree

    await until(there, f"the Page {cell}")


def last(window, cell):
    """How the last Run of ``cell`` does, by what the window was told and in the way it takes it."""
    runs = [
        run
        for said in window.commands
        if said["op"] == "runs.ran"
        for run in said["runs"]
        if run["cell"] == cell
    ]
    newest = max(runs, key=lambda run: (run["began"], run["ended"] or 0), default={})
    return newest.get("state")


def branch(window, cell):
    held = window.tree.get(CELLS, {}).get(f"in/{cell}") or {"cells": [], "more": None}
    return held["cells"], held["more"]


async def test_any_cell_opens_as_what_it_is_and_becomes_a_page_in_its_place(tmp_path):
    async with OpenedSpace(tmp_path / "it", SPECS) as space, Window(space.port) as window:
        given = {"attributes": {"icon": "emoji:x", "count": 3, "long": "a" * 10_000}}
        args = "args = {}\n" + "# and so on\n" * 1000
        plain = await made(space, ROOT, "plain", cls=["job", "nightly"], **given)
        content = {"spec": "gone.away", "version": "7", "args": args}
        gone = await made(space, plain, "gone", **content)
        (page,) = await space.run(nuspace.add("nuspace.page", plain))

        await window.go("/c/plain")
        said = await itself(window, plain)
        assert window.address == "/c/plain"
        assert (said["name"], said["icon"], said["kind"]) == ("plain", "emoji:x", "job")
        assert (said["cls"], said["spec"], said["version"]) == (["job", "nightly"], "", "")
        held = dict(said["attributes"])
        assert held["count"] == "3"
        assert len(held["long"]) < 500
        await until(lambda: branch(window, plain) == ([gone, page], False))

        # Nobody has its Spec, and nobody has to.
        await window.go(f"/c/@{gone}")
        said = await itself(window, gone)
        await until(lambda: window.address == "/c/plain/gone")
        assert (said["spec"], said["version"], said["kind"]) == ("gone.away", "7", "cell")
        assert said["args"].startswith("args = {}")
        assert len(said["args"]) < 5000
        assert [crumb["name"] for crumb in said["trail"]] == ["plain"]
        await space.run(Cell.from_id(plain).set_name("fancy"))
        await until(lambda: window.address == "/c/fancy/gone")
        await until(lambda: said["trail"][0]["name"] == "fancy")
        assert await space.run(Runs.by_cell(gone).count()) == 0

        await window.go(f"/c/@{page}")
        await as_page(window, page)
        assert not [at for at in window.tree if at[:-1] == CELLS]
        for path in ("/c/web", "/c/sys/ctl"):
            await window.go(path)
            id = await space.run(nu.Str(Cell.from_path(path[2:])))
            assert (await itself(window, id))["name"] == path.split("/")[-1]
            await until(lambda id=id: last(window, id) == "going")
        await window.go(f"/c/@{ROOT}")
        await itself(window, ROOT)

        # The class says how it opens, also while it is open, both ways.
        await window.go(f"/c/@{page}")
        await as_page(window, page)
        await space.run(Cell.from_id(page).remove_class("page"))
        assert (await itself(window, page))["kind"] == "mp-proc"
        await space.run(Cell.from_id(page).add_class("page"))
        await as_page(window, page)
        # With nothing to run it is no Page, until it gets something.
        await window.go(f"/c/@{plain}")
        await space.run(Cell.from_id(plain).set_class(["page"]))
        said = await itself(window, plain)
        await until(lambda: said["kind"] == "folder")
        await space.run(Cell.from_id(plain).set_content("nuspace.page", "0.1.0"))
        await as_page(window, plain)
        await window.go("/c/nope")
        await until(lambda: window.tree[("solo",)]["missing"] == "/c/nope")
    assert "could not" not in space.said.read_text()


async def test_a_branch_shows_a_page_at_a_time_and_follows_what_shows(tmp_path):
    async with OpenedSpace(tmp_path / "it") as space, Window(space.port) as window:
        many = await made(space, ROOT, "many")
        body = nu.ForRangeDo(0, 250, lambda nr: add(many, nu.Str("c") + nu.str(nr)))
        await space.run(kv.atomic(body))
        await until(lambda: window.tree[CELLS].get(f"cell/{many}", {}).get("inside") is True)
        assert branch(window, many) == ([], None)

        def rows(count, more):
            cells, has_more = branch(window, many)
            there = [window.tree[CELLS].get(f"cell/{id}") for id in cells]
            return len(cells) == count and has_more is more and all(there)

        # In the sidebar and on the stage it is one branch.
        await window.says(("sidebar",), "cell.fold", cell=many, open=True)
        await until(lambda: rows(100, True))
        await window.go("/c/many")
        await itself(window, many)
        for count, more in ((200, True), (250, False)):
            await window.says(CELLS, "cell.more", cell=many)
            await until(lambda count=count, more=more: rows(count, more))
        first = branch(window, many)[0][0]
        new = await made(space, many, "new")
        await space.run(Cell.from_id(many).prepend(new))
        await until(lambda: branch(window, many)[0][:2] == [new, first] and rows(251, False))
        await space.run(add(new, "inner", cls=["block"]))
        await until(lambda: window.tree[CELLS][f"cell/{new}"]["inside"])
        await window.says(("sidebar",), "cell.fold", cell=many, open=False)
        await until(lambda: window.tree[("sidebar",)]["unfolded"] == [])
        assert rows(251, False)
        await window.go("/c/web")
        await until(lambda: window.tree[CELLS][f"in/{many}"] is None)


async def test_a_window_hears_how_the_last_run_of_each_cell_does(tmp_path):
    async with OpenedSpace(tmp_path / "it", SPECS) as space:
        top = await made(space, ROOT, "jobs")
        job, other = [await made(space, top, name) for name in ("job", "other")]
        before = await began(space, other)
        await space.run(end(before, "failed", error="ValueError: no such column"))
        async with Window(space.port) as window:
            # What happened before is told as it comes into a list.
            await until(lambda: branch(window, ROOT)[0])
            assert last(window, other) is None
            await window.says(("sidebar",), "cell.fold", cell=top, open=True)
            await until(lambda: last(window, other) == "failed")

            first = await began(space, job)
            await until(lambda: last(window, job) == "going")
            await space.run(end(first, "failed", error="ValueError: no such column"))
            await until(lambda: last(window, job) == "failed")
            # Two at once, as with two windows on one Page: the last one counts.
            second, third = [await began(space, job) for _ in range(2)]
            await until(lambda: last(window, job) == "going")
            told = len(window.commands)
            await space.run(end(second, "failed", error="ValueError: no such column"))
            await until(lambda: len(window.commands) > told)
            assert last(window, job) == "going"
            await space.run(end(third, "ok"))
            await until(lambda: last(window, job) == "ok")

            # Also of one that shows nowhere, and one that is run for real.
            broken = await made(space, top, "broken", spec="space.broken", version="1")
            await window.says(("sidebar",), "cell.fold", cell=top, open=False)
            hidden = await made(space, job, "hidden", spec="space.broken", version="1")
            for cell in (broken, hidden):
                await space.run(start(cell, again="never"))
                await until(lambda cell=cell: last(window, cell) == "failed")
            error = window.commands[-1]["runs"][0]["error"]
            assert "no such column" in error


async def test_what_a_killed_space_left_going_is_over_when_it_starts_again(tmp_path):
    space = OpenedSpace(tmp_path / "it", SPECS)

    async def going():
        return await space.run(Runs.by_state("going").to_list())

    async with space:
        once, always = [
            await made(space, ROOT, name, spec="space.waits", version="1")
            for name in ("once", "always")
        ]
        await space.run(start(once, again="never"))
        await space.run(start(always, again="always"))
        (page,) = await space.run(nuspace.add("nuspace.page", ROOT))
        with contextlib.suppress(ConnectionClosedError):
            async with Window(space.port) as window:
                await as_page(window, page)
                await until(lambda: last(window, always) == "going")
                left = await going()
                os.kill(space.pid, signal.SIGKILL)
    async with space, Window(space.port, address="/c/once") as window:
        assert not set(left) & set(await going())
        # What ctl keeps is begun again, and what was to run once isn't.
        await until(lambda: last(window, always) == "going")
        await itself(window, once)
        assert last(window, once) == "cancelled"
        exits = Runs.of(left).map(lambda run: run.exit).to_set()
        assert await space.run(exits) == {"cancelled"}
