"""``make`` and ``add``: new cells."""

from __future__ import annotations

import pytest

import nu
import nustd.kv as kv
from nuspace.cell import Cell, add, attach, edit, make
from nuspace.errors import Exists, Refused
from nuspace.store import ROOT, Space


async def names(space, cell):
    """The names of the children of ``cell``, in order."""
    return await space.run(Cell(cell).children().map(lambda id: Cell(id).name).to_list())


async def test_make_gives_a_detached_cell_with_nothing_on_it(space, ids):
    tree, stored = await space.tree(), await space.stored()
    id = await space.made(make)
    stored["nodes"][id] = {"cls": [], "attributes": {}}
    stored["entries"][id] = {"children": []}
    stored["indexes"]["by_name"][id] = {"ids": {}}
    stored["indexes"]["detached"][id] = True
    assert await space.stored() == stored
    assert await space.tree() == tree


async def test_a_cell_is_made_detached_then_named_and_attached(space):
    id = await space.made(make)
    await space.refused(attach(id, ROOT), Refused, f"^cell {id} has no name$")
    await space.run(edit(id, name="draft") >> attach(id, ROOT))
    assert await space.tree() == {"draft": {}}


async def test_add_writes_a_node_and_an_entry_and_nothing_else(space, ids):
    stored, team = await space.stored(), ids["team"]
    id = await space.made(add, team, "notes", cls=["web", "board"], attributes={"icon": "bot"})
    node = {"name": "notes", "cls": ["web", "board"], "attributes": {"icon": "bot"}}
    stored["nodes"][id] = node
    stored["entries"][id] = {"children": []}
    stored["entries"][team]["children"].append(id)
    stored["indexes"]["parents"][id] = team
    stored["indexes"]["by_name"][id] = {"ids": {}}
    stored["indexes"]["by_name"][team]["ids"]["notes"] = id
    assert await space.stored() == stored


async def test_add_with_a_name_alone_gives_no_class_and_no_attributes(space):
    id = await space.made(add, ROOT, "team")
    node = await space.run(kv.atomic(Space.nodes[id]))
    assert node == {"name": "team", "cls": [], "attributes": {}}


async def test_add_is_make_edit_and_attach_in_one(space, ids):
    slots = {"name": "x", "cls": ["web"], "attributes": {"size": 1}}
    by_hand = await space.made(make)
    await space.run(edit(by_hand, **slots) >> attach(by_hand, ids["team"], first=True))
    at_once = await space.made(add, ids["ideas"], first=True, **slots)
    nodes = (await space.stored())["nodes"]
    assert nodes[by_hand] == nodes[at_once]


async def test_cells_under_different_parents_can_have_the_same_name(space, ids):
    await space.run(add(ids["ideas"], "team") >> add(ids["helper"], "team"))
    assert await space.tree() == {"team": {"ideas": {"team": {}}, "helper": {"team": {}}}}


async def test_a_new_cell_can_go_under_a_detached_one(space):
    loose = await space.made(make)
    id = await space.made(add, loose, "x")
    stored = await space.stored()
    assert stored["indexes"]["parents"] == {id: loose}
    assert set(stored["indexes"]["detached"]) == {loose}
    assert await space.tree() == {}


@pytest.mark.parametrize(
    ("place", "order"),
    [
        ({}, ["ideas", "helper", "new"]),
        ({"first": True}, ["new", "ideas", "helper"]),
        ({"first": False}, ["ideas", "helper", "new"]),
        ({"before": "ideas"}, ["new", "ideas", "helper"]),
        ({"before": "helper"}, ["ideas", "new", "helper"]),
        ({"after": "ideas"}, ["ideas", "new", "helper"]),
        ({"after": "helper"}, ["ideas", "helper", "new"]),
    ],
)
async def test_add_puts_the_cell_last_or_where_it_is_told(space, ids, place, order):
    where = {side: ids.get(cell, cell) for side, cell in place.items()}
    await space.run(add(ids["team"], "new", **where))
    assert await names(space, ids["team"]) == order


async def test_add_refuses_a_taken_name(space, ids):
    reason = f"^the name ideas is taken in {ids['team']}$"
    await space.refused(add(ids["team"], "ideas"), Exists, reason)


async def test_add_refuses_a_sibling_from_elsewhere(space, ids):
    reason = f"^{ids['ideas']} is not another child of root$"
    for side in ("before", "after"):
        await space.refused(add(ROOT, "x", **{side: ids["ideas"]}), Refused, reason)


async def test_add_refuses_what_edit_refuses(space):
    await space.refused(add(ROOT, "a b"), Refused, "^the name 'a b' is not a slug$")
    await space.refused(add(ROOT, None), Refused, "^the name None is not a slug$")
    await space.refused(add(ROOT, "x", cls="web"), Refused, "is not a list of slugs$")
    await space.refused(add(ROOT, "x", attributes={"id": 1}), Refused, "^the attribute 'id' is not")


# --- into ---


async def test_into_holds_the_new_id_for_what_comes_next(space):
    def team(new: nu.Ref):
        return add(ROOT, "team", into=new) >> add(new, "ideas") >> edit(new, cls=["web"])

    for term in (nu.let(team, new=""), kv.atomic(nu.let(team, new="") >> edit(ROOT, name="home"))):
        await space.run(term >> edit(Cell.from_path("/team"), name="done"))
        done = Cell.from_path("/done")
        assert await names(space, done) == ["ideas"]
        assert await space.run(done.cls) == ["web"]
        await space.run(edit(done, name=nu.Str("old-") + done.id))


async def test_into_can_be_a_place_in_the_space(space, ids):
    team = ids["team"]
    await space.run(add(ROOT, "new", into=Space.nodes[team].attributes["made"]))
    new = await space.run(Cell.from_path("/new"))
    assert await space.run(Cell(team).attributes) == {"made": new}
