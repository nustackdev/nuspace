"""``select`` and ``matches``: which cells a selector finds, going down and coming up."""

from __future__ import annotations

import pytest

import nu
import nustd.kv as kv
from nuspace import ROOT, Cell, Space, add, detach, edit


@pytest.fixture
async def tree(space):
    """The names of the cells by id. ``team`` is a board, ``inner`` a board inside it."""
    team = await space.made(add, ROOT, "team", cls=["board"])
    inner = await space.made(add, team, "inner", cls=["board", "web"])
    made = {ROOT: "/", team: "team", inner: "inner"}
    for parent, name, cls, attributes in (
        (inner, "chart", ["web"], {"count": 3, "done": True}),
        (inner, "status", [], {}),
        (team, "helper", ["web", "service"], {"icon": "bot", "title": 'a "b"'}),
        (ROOT, "status", ["web"], {"count": "3", "done": None}),
        (ROOT, "draft", [], {}),
    ):
        id = await space.made(add, parent, name, cls=cls, attributes=attributes)
        made[id] = f"{made[parent]}/{name}".replace("//", "/")
    return made


async def found(space, tree, selector, cell=ROOT):
    ids = await space.run(Cell.from_id(cell).select(selector).to_list())
    return [tree[id] for id in ids]


SELECTORS = {
    "*": ["team", "inner", "inner/chart", "inner/status", "team/helper", "/status", "/draft"],
    "status": ["inner/status", "/status"],
    ".web": ["inner", "inner/chart", "team/helper", "/status"],
    ".web.service": ["team/helper"],
    ".board .web": ["inner", "inner/chart", "team/helper"],
    ".board > .web": ["inner", "inner/chart", "team/helper"],
    ".board > .board > .web": ["inner/chart"],
    ".board .board .web": ["inner/chart"],
    "team > .web": ["inner", "team/helper"],
    "team status": ["inner/status"],
    "team > status": [],
    "[count]": ["inner/chart", "/status"],
    "[count=3]": ["inner/chart", "/status"],
    "[done=true]": ["inner/chart"],
    "[done=null]": ["/status"],
    r'[title="a \"b\""]': ["team/helper"],
    "status.web[count=3]": ["/status"],
}


async def test_select_from_root_finds_what_matches_says(space, tree):
    for selector, names in SELECTORS.items():
        assert await found(space, tree, selector) == names, selector
        matching = {
            name for id, name in tree.items() if await space.run(Cell.from_id(id).matches(selector))
        }
        assert matching - {"/"} == set(names), selector
        assert ("/" in matching) == (selector == "*")


async def test_a_selector_starts_below_its_cell(space, tree):
    ids = {name: id for id, name in tree.items()}
    team = ids["team"]
    assert await found(space, tree, "> *") == ["team", "/status", "/draft"]
    assert await found(space, tree, "> .web", team) == ["inner", "team/helper"]
    assert await found(space, tree, "> .web > .web", team) == ["inner/chart"]
    assert await found(space, tree, ".board > .web", team) == ["inner/chart"]
    assert await found(space, tree, f"#{ids['inner']} > status") == ["inner/status"]
    assert not await space.run(Cell.from_id(ids["inner"]).matches("> .web"))


async def test_matches_counts_every_ancestor_root_too(space, tree):
    await space.run(edit(ROOT, cls=["home"]))
    draft = Cell.from_path("/draft")
    assert await space.run(draft.matches(".home > draft"))
    assert await found(space, tree, ".home > draft") == []


@pytest.fixture
def reads(monkeypatch):
    """The cells whose children were read, in order."""
    from nuspace.cell import find

    seen, met = [], find._met

    def counted(due, parts, id, nodes):
        seen.append(id)
        return met(due, parts, id, nodes)

    monkeypatch.setattr(find, "_met", counted)
    return seen


async def test_select_reads_no_more_than_it_needs(space, tree, reads):
    def visited():
        names = [tree[id] for id in reads]
        reads.clear()
        return names

    root = Cell.from_id(ROOT)
    assert tree[await space.run(root.select(".web").first())] == "inner"
    assert visited() == ["team", "inner"]
    assert await found(space, tree, "> .web") == ["/status"]
    assert visited() == ["team", "/status", "/draft"]
    assert await found(space, tree, "team > .web") == ["inner", "team/helper"]
    assert "inner/chart" in visited()


async def test_a_loop_may_change_what_it_selects(space, tree):
    root = Cell.from_id(ROOT)
    await space.run(nu.ForEachDo(root.select(".web"), lambda id: detach(Cell.from_id(id))))
    assert await space.tree() == {"team": {}, "draft": {}}


async def test_changing_a_selection_in_one_atomic_takes_a_list(space, tree):
    webs = Cell.from_id(ROOT).select(".web").to_list()
    await space.run(kv.atomic(nu.ForEachDo(webs, lambda id: detach(Cell.from_id(id)))))
    assert await space.tree() == {"team": {}, "draft": {}}
    assert await space.run(kv.atomic(Space.indexes.detached.len())) == 4
