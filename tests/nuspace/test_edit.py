"""``edit``, ``set_attribute`` and ``del_attribute``: a cell itself."""

from __future__ import annotations

import enum
import math

import pytest

import nustd.kv as kv
from nuspace.cell import Cell, add, del_attribute, detach, edit, make, set_attribute
from nuspace.errors import Exists, Refused
from nuspace.store import ROOT, Space


class Size(enum.IntEnum):
    BIG = 1


class Text(str):
    """A str, but not the type."""


async def node(space, cell):
    return await space.run(kv.atomic(Space.nodes[cell]))


@pytest.fixture
async def cell(space, ids):
    """``helper``, with everything set."""
    await space.run(edit(ids["helper"], cls=["web"], attributes={"icon": "bot", "size": 1}))
    return ids["helper"]


# --- edit ---


@pytest.mark.parametrize(
    "slots",
    [
        {},
        {"cls": ["board", "web"]},
        {"cls": []},
        {"attributes": {"title": "Notes v1.2"}},
        {"attributes": {}},
        {"cls": ["a"], "attributes": {"b": 1}},
    ],
)
async def test_edit_sets_what_is_given_and_leaves_the_rest(space, cell, slots):
    stored = await space.stored()
    await space.run(edit(cell, **slots))
    stored["nodes"][cell] |= slots
    assert await space.stored() == stored


async def test_a_class_is_kept_as_it_is_given(space, cell):
    await space.run(edit(cell, cls=("web", "a", "web")))
    assert (await node(space, cell))["cls"] == ["web", "a", "web"]


async def test_a_list_changed_after_the_edit_does_not_change_the_cell(space, cell):
    cls, attributes = ["web"], {"icon": "bot"}
    await space.run(edit(cell, cls=cls, attributes=attributes))
    cls.append("not a slug")
    attributes["class"] = None
    assert await node(space, cell) == {
        "name": "helper",
        "cls": ["web"],
        "attributes": {"icon": "bot"},
    }


@pytest.mark.parametrize(
    ("slots", "reason"),
    [
        ({"name": ""}, "^the name '' is not a slug$"),
        ({"name": "a b"}, "^the name 'a b' is not a slug$"),
        ({"name": ".."}, "is not a slug$"),
        ({"name": "a/b"}, "is not a slug$"),
        ({"name": "a\n"}, "is not a slug$"),
        ({"name": "\u00e9"}, "is not a slug$"),
        ({"name": 5}, "^the name 5 is not a slug$"),
        ({"cls": "web"}, "^the class 'web' is not a list of slugs$"),
        ({"cls": None}, "^the class None is not a list of slugs$"),
        ({"cls": {"web": 1}}, "is not a list of slugs$"),
        ({"cls": ["web", "a.b"]}, r"^the class \['web', 'a.b'\] is not a list of slugs$"),
        ({"cls": [1]}, "is not a list of slugs$"),
        ({"attributes": None}, "^the attributes None are not a dict$"),
        ({"attributes": ["icon"]}, r"^the attributes \['icon'\] are not a dict$"),
        (
            {"attributes": {"a b": 1}},
            "^the attribute 'a b' is not a slug, or is called id, name, class$",
        ),
        ({"attributes": {1: 1}}, "^the attribute 1 is not a slug"),
        ({"attributes": {"ok": 1, "id": 1}}, "^the attribute 'id' is not a slug, or is called id"),
        ({"attributes": {"name": 1}}, "^the attribute 'name' is not a slug, or is called id"),
        ({"attributes": {"class": 1}}, "^the attribute 'class' is not a slug, or is called id"),
    ],
)
async def test_edit_refuses_what_is_no_slug(space, cell, slots, reason):
    await space.refused(edit(cell, **slots), Refused, reason)


async def test_a_refused_part_of_an_edit_takes_the_others_with_it(space, cell):
    good = {"name": "new", "cls": ["new"], "attributes": {"new": 1}}
    for bad in ({"name": "a b"}, {"cls": ["a b"]}, {"attributes": {"a b": 1}}):
        await space.refused(edit(cell, **good | bad), Refused)


# --- names ---


async def test_a_rename_changes_the_name_and_no_entry(space, ids, cell):
    stored, team = await space.stored(), ids["team"]
    await space.run(edit(cell, name="aide"))
    stored["nodes"][cell]["name"] = "aide"
    names = stored["indexes"]["by_name"][team]["ids"]
    names["aide"] = names.pop("helper")
    assert await space.stored() == stored
    assert await space.tree() == {"team": {"ideas": {}, "aide": {}}}


async def test_a_name_given_up_can_be_taken(space, ids):
    await space.run(edit(ids["ideas"], name="old") >> edit(ids["helper"], name="ideas"))
    assert await space.tree() == {"team": {"old": {}, "ideas": {}}}


async def test_the_name_of_a_sibling_is_refused(space, ids):
    reason = f"^the name ideas is taken in {ids['team']}$"
    await space.refused(edit(ids["helper"], name="ideas"), Exists, reason)


async def test_a_cell_may_be_given_the_name_it_has(space, cell):
    stored = await space.stored()
    await space.run(edit(cell, name="helper"))
    assert await space.stored() == stored


async def test_detached_cells_can_share_a_name(space, ids):
    one, two = await space.made(make), await space.made(make)
    await space.run(edit(one, name="team") >> edit(two, name="team"))
    nodes = (await space.stored())["nodes"]
    assert nodes[one]["name"] == nodes[two]["name"] == nodes[ids["team"]]["name"] == "team"


async def test_a_cell_with_a_parent_can_not_lose_its_name(space, ids):
    team, ideas = ids["team"], ids["ideas"]
    await space.refused(
        edit(team, name=None), Refused, f"^cell {team} has a parent and needs a name$"
    )
    await space.run(detach(team))
    await space.refused(edit(ideas, name=None), Refused, "has a parent and needs a name$")


async def test_root_and_a_detached_cell_can_lose_their_names(space, ids):
    await space.run(edit(ROOT, name="home") >> detach(ids["team"]))
    for id in (ROOT, ids["team"]):
        await space.run(edit(id, name=None))
        assert await node(space, id) == {"cls": [], "attributes": {}}
        await space.run(edit(id, name=None) >> edit(id, name="back"))
        assert (await node(space, id))["name"] == "back"


# --- attributes ---


@pytest.mark.parametrize(
    "value",
    ["bot", "", "Notes v1.2", "a\n\u00e9 \x00", 0, -1, 10**100, 1.5, -0.0, math.inf, True, False],
    ids=repr,
)
async def test_an_attribute_keeps_its_value_and_its_type(space, ids, value):
    await space.run(
        set_attribute(ids["ideas"], "size", value)
        >> edit(ids["helper"], attributes={"size": value})
        >> add(ROOT, "x", attributes={"size": value})
    )
    for cell in (Cell(ids["ideas"]), Cell(ids["helper"]), Cell.from_path("/x")):
        kept = (await space.run(cell.attributes))["size"]
        assert (type(kept), repr(kept)) == (type(value), repr(value))


@pytest.mark.parametrize(
    "value",
    [None, [1], {"w": 1}, (1,), {1}, b"x", 1j, Size.BIG, Text("x"), print],
    ids=lambda value: type(value).__name__,
)
async def test_an_attribute_of_another_type_is_refused(space, cell, value):
    kind = type(value).__name__
    for change in (
        set_attribute(cell, "size", value),
        edit(cell, attributes={"ok": 1, "size": value}),
        add(ROOT, "x", attributes={"size": value}),
    ):
        reason = f"^the attribute size is of type {kind}, not a str, int, float or bool$"
        await space.refused(change, Refused, reason)


async def test_set_attribute_adds_or_replaces_one(space, cell):
    stored = await space.stored()
    await space.run(set_attribute(cell, "size", "big") >> set_attribute(cell, "done", True))
    stored["nodes"][cell]["attributes"] = {"icon": "bot", "size": "big", "done": True}
    assert await space.stored() == stored


async def test_del_attribute_removes_one(space, cell):
    stored = await space.stored()
    await space.run(del_attribute(cell, "icon"))
    stored["nodes"][cell]["attributes"] = {"size": 1}
    assert await space.stored() == stored


async def test_del_attribute_leaves_a_cell_without_it_as_it_is(space, cell):
    stored = await space.stored()
    await space.run(del_attribute(cell, "nope"))
    assert await space.stored() == stored


@pytest.mark.parametrize("name", ["id", "name", "class", "a b", "", 3, None])
async def test_a_name_no_attribute_can_have_is_refused(space, cell, name):
    reason = f"^the attribute {name!r} is not a slug, or is called id, name, class$"
    for change in (set_attribute(cell, name, 1), del_attribute(cell, name)):
        await space.refused(change, Refused, reason)


async def test_root_is_edited_like_any_other(space):
    await space.run(edit(ROOT, name="home", cls=["web"]) >> set_attribute(ROOT, "icon", "bot"))
    root = {"name": "home", "cls": ["web"], "attributes": {"icon": "bot"}}
    assert await node(space, ROOT) == root
