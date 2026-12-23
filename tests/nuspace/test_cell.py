"""``Cell``: by path and by id, what it reads, where it leads, and what none looks like."""

from __future__ import annotations

import pytest

import nu
import nustd.kv as kv
from nu.lang import is_null
from nuspace import ROOT, Cell, Missing, add, attach, detach, edit


@pytest.fixture
async def ids(space):
    """``/team/ideas``, ``/team/helper`` and ``/status``, by name."""
    team = await space.made(add, ROOT, "team")
    return {
        "team": team,
        "ideas": await space.made(add, team, "ideas"),
        "helper": await space.made(
            add, team, "helper", cls=["web"], attributes={"icon": "bot", "size": 3}
        ),
        "status": await space.made(add, ROOT, "status"),
    }


async def names(space, stream):
    """The cells of a stream, by name."""
    named = stream.map(lambda id: Cell.from_id(id).name.fallback("(none)"))
    return await space.run(named.to_list())


async def test_a_path_leads_to_a_cell(space, ids):
    for path, name in (
        ("/team", "team"),
        ("/team/ideas", "ideas"),
        ("/team/ideas/../helper", "helper"),
        ("/./team/.", "team"),
    ):
        assert await space.run(Cell.from_path(path)) == ids[name]
    assert await space.run(Cell.from_path("/")) == ROOT


async def test_at_starts_from_the_cell_or_from_root(space, ids):
    ideas = Cell.from_id(ids["ideas"])
    assert await space.run(ideas.at("../helper")) == ids["helper"]
    assert await space.run(ideas.at(".")) == ids["ideas"]
    assert await space.run(ideas.at("/status")) == ids["status"]
    assert await space.run(ideas.at("..").at("..").at("team")) == ids["team"]


async def test_path_and_id_may_be_terms(space, ids):
    assert await space.run(Cell.from_path(nu.Str("/") + "team")) == ids["team"]
    assert await space.run(Cell.from_id(Cell.from_path("/team"))) == ids["team"]
    with pytest.raises(ValueError, match=r"use \.at\('team'\)"):
        await space.run(Cell.from_path(nu.Str("te") + "am"))


def test_text_known_at_build_is_checked_at_build():
    with pytest.raises(ValueError, match=r"use \.at\('team/ideas'\)"):
        Cell.from_path("team/ideas")
    for typo in (
        lambda: Cell.from_path("/a//b"),
        lambda: Cell.from_id("x").at("a b"),
        lambda: Cell.from_id("x").select(".a >"),
        lambda: Cell.from_id("x").matches("[name]"),
    ):
        with pytest.raises(ValueError, match="position"):
            typo()


async def test_a_cell_is_looked_up_on_every_use(space, ids):
    cell = Cell.from_path("/team/ideas")
    assert await space.run(cell) == ids["ideas"]
    await space.run(edit(cell, name="plans") >> edit(ids["helper"], name="ideas"))
    assert await space.run(cell) == ids["helper"]


async def test_what_a_cell_has(space, ids):
    helper = Cell.from_id(ids["helper"])
    assert await space.run(helper.id) == ids["helper"]
    assert await space.run(helper.name.upper()) == "HELPER"
    assert await space.run(helper.cls) == ["web"]
    assert await space.run(helper.attributes) == {"icon": "bot", "size": 3}
    assert await space.run(helper.path()) == "/team/helper"
    assert await space.run(Cell.from_id(ROOT).path()) == "/"


async def test_walking_goes_in_tree_order(space, ids):
    root, team, ideas = Cell.from_path("/"), Cell.from_path("/team"), Cell.from_path("/team/ideas")
    assert await space.run(ideas.parent()) == ids["team"]
    assert await names(space, root.children()) == ["team", "status"]
    assert await names(space, root.descendants()) == ["team", "ideas", "helper", "status"]
    assert await names(space, team.siblings()) == ["status"]
    assert await space.run(ideas.ancestors().to_list()) == [ids["team"], ROOT]
    await space.run(attach(ids["helper"], team, first=True))
    assert await names(space, root.descendants()) == ["team", "helper", "ideas", "status"]


async def test_a_detached_cell_reaches_its_own_subtree_and_has_no_path(space, ids):
    await space.run(detach(ids["team"]))
    team, ideas = Cell.from_id(ids["team"]), Cell.from_id(ids["ideas"])
    assert await space.run(team.exists())
    assert not await space.run(Cell.from_path("/team").exists())
    assert await names(space, team.descendants()) == ["ideas", "helper"]
    assert await space.run(ideas.ancestors().to_list()) == [ids["team"]]
    assert await space.run(ideas.at("../helper")) == ids["helper"]
    for cell in (team, ideas):
        assert is_null(await space.run(cell.path()))


@pytest.mark.parametrize(
    "cell", [Cell.from_path("/nope/deeper"), Cell.from_id("nope"), Cell.from_path("/").parent()]
)
async def test_none_is_an_answer(space, ids, cell):
    assert not await space.run(cell.exists())
    for read in (cell, cell.id, cell.name, cell.cls, cell.attributes, cell.path(), cell.at("x")):
        assert is_null(await space.run(read))
    assert await space.run(cell.name.fallback("none")) == "none"
    for step in (cell.children, cell.siblings, cell.ancestors, cell.descendants):
        assert await space.run(step().to_list()) == []
    assert not await space.run(cell.matches("*"))


async def test_ops_take_cells_and_say_which_one_is_missing(space, ids):
    ideas = Cell.from_path("/team/ideas")
    await space.run(
        attach(ideas, Cell.from_path("/"), before=Cell.from_path("/status"))
        >> add(Cell.from_path("/status"), "new")
    )
    assert await space.tree() == {"team": {"helper": {}}, "ideas": {}, "status": {"new": {}}}
    for change, where in (
        (detach(ideas), "at /team/ideas: no ideas in"),
        (attach(ids["ideas"], Cell.from_path("/zip/zap")), "at /zip/zap: no zip in root"),
        (add(ROOT, "x", before=Cell.from_id("nope")), "nope"),
        (edit(Cell.from_path("/status").at("../zip"), name="x"), r"at \.\./zip: no zip in root"),
    ):
        with pytest.raises(Missing, match=f"no cell {where}"):
            await space.run(change)


async def test_reads_join_the_atomic_around_them(space, ids):
    new = Cell.from_path("/team/new")
    await space.run(kv.atomic(add(Cell.from_path("/team"), "new") >> edit(new, cls=["x"])))
    assert await space.run(new.cls) == ["x"]
