"""Moving Cells in the sidebar: where they land, under which name, and what is refused."""

from __future__ import annotations

import pytest
from opened import OpenedSpace
from window import Window, until

import nu
import nuspace
from nucell.cell import Cell, add
from nucell.store import ROOT


pytestmark = pytest.mark.timeout(60)

CELLS = ("cells",)


async def test_a_cell_moves_with_all_inside_it_and_its_page_goes_on(tmp_path):
    space = OpenedSpace(tmp_path / "it")

    async def made(parent, name):
        await space.run(add(parent, name))
        return await space.run(nu.Str(Cell.from_id(parent) / name))

    async def inside(cell):
        return await space.run(Cell.from_id(cell).children().map(lambda one: one.name).to_list())

    async with space, Window(space.port) as window:

        async def move(cell, into, before=""):
            await window.says(("sidebar",), "cell.move", cell=cell, into=into, before=before)

        async def lists(cell, *names):
            def said():
                held = window.tree.get(CELLS, {})
                ids = (held.get(f"in/{cell}") or {}).get("cells", [])
                return [held.get(f"cell/{id}", {}).get("name") for id in ids]

            await until(lambda: said() == list(names), f"{names} in {cell}, not {said()}")

        team, plan, notes = [await made(ROOT, name) for name in ("team", "plan", "notes")]
        (page,) = await space.run(nuspace.add("nuspace.page", ROOT))
        (text,) = await space.run(nuspace.add("nuspace.markdown", page, text="hi"))
        sys, web = [await space.run(nu.Str(Cell.from_path(path))) for path in ("/sys", "/web")]
        await window.go(f"/c/@{page}")
        at = await until(lambda: window.run_of(page))
        await window.says(("sidebar",), "cell.fold", cell=team, open=True)

        # Among its own, to the end and before one.
        await move(team, ROOT)
        await lists(ROOT, "sys", "web", "plan", "notes", "page", "team")
        await move(page, ROOT, plan)
        await lists(ROOT, "sys", "web", "page", "plan", "notes", "team")
        await move(notes, ROOT, notes)
        await lists(ROOT, "sys", "web", "page", "plan", "team", "notes")

        # Into another, with a number where its name is taken there but not where it was.
        await made(team, "page")
        await made(ROOT, "page-2")
        await move(page, team)
        await lists(team, "page", "page-2")
        # What its address is spelled from.
        node = window.tree[at]
        await until(lambda: [one["name"] for one in node["trail"]] == ["team"])
        assert node["name"] == "page-2"
        assert window.run_of(page) == at
        assert await inside(page) == ["markdown"]
        await move(plan, team, page)
        await lists(team, "page", "plan", "page-2")
        # One that is no longer there to be before: it comes last.
        await move(notes, team, sys)
        await lists(team, "page", "plan", "page-2", "notes")
        await move(page, ROOT, sys)
        # Its new name is taken at the top.
        await lists(ROOT, "page-2-2", "sys", "web", "team", "page-2")

        # All of it is refused, and nothing is written.
        gone = await made(ROOT, "gone")
        await space.run(Cell.from_id(gone).detach())
        for cell, into in (
            *((team, team), (team, plan), (plan, gone), (gone, ROOT), (plan, "nope")),
            *(("nope", plan), (ROOT, plan)),
        ):
            await move(cell, into)
        await move(plan, ROOT)
        await lists(ROOT, "page-2-2", "sys", "web", "team", "page-2", "plan")
        assert await inside(team) == ["page", "notes"]
        assert await inside(page) == ["markdown"]

        # A Block and what runs the space move as any other, and take any other in.
        await move(text, team)
        await lists(team, "page", "notes", "markdown")
        await move(plan, text)
        await lists(ROOT, "page-2-2", "sys", "web", "team", "page-2")
        assert await inside(text) == ["plan"]
        await move(notes, web)
        await lists(team, "page", "markdown")
        assert "notes" in await inside(web)
        await move(sys, team)
        await lists(ROOT, "page-2-2", "web", "team", "page-2")
        await lists(team, "page", "markdown", "sys")
    assert space.said.read_text().count("could not do it") == 7


async def test_what_is_open_hears_of_those_above_it_after_a_move(tmp_path):
    async with OpenedSpace(tmp_path / "it") as space, Window(space.port) as window:

        async def made(into, name):
            await space.run(add(into, name))
            return await space.run(nu.Str(Cell.from_id(into) / name))

        team, plan = await made(ROOT, "team"), await made(ROOT, "plan")
        lead = await made(team, "lead")
        (page,) = await space.run(nuspace.add("nuspace.page", ROOT))
        await window.opens(page, plan)
        at = await until(lambda: window.run_of(page))

        async def said(*names):
            for place in (at, (*CELLS, plan)):

                def trail(place=place):
                    return [one["name"] for one in window.tree.get(place, {}).get("trail", ())]

                await until(lambda trail=trail: trail() == list(names), f"{names}, not {trail()}")

        await said()
        for cell in (page, plan):
            await window.says(("sidebar",), "cell.move", cell=cell, into=lead, before="")
        await said("team", "lead")
        # Of the one it went into, of one further up, and of what goes with it.
        await space.run(Cell.from_id(lead).set_name("chief"))
        await said("team", "chief")
        await space.run(Cell.from_id(team).set_name("crew"))
        await said("crew", "chief")
        await window.says(("sidebar",), "cell.move", cell=lead, into=ROOT, before="")
        await said("chief")
        # The address it has now leads to it.
        await window.says(("viewers",), "address.find", address="/c/chief/page")
        await until(lambda: [one["cell"] for one in window.commands if "cell" in one] == [page])
        assert window.run_of(page) == at
        # Its new place is known too once it is gone from there.
        await space.run(Cell.from_id(lead).set_name("lead"))
        await said("lead")
        window.commands.clear()
        await window.says(("viewers",), "address.find", address="/c/chief/page")
        await until(lambda: [one["cell"] for one in window.commands if "cell" in one] == [page])
    assert "could not do it" not in space.said.read_text()
