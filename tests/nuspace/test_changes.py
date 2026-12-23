"""The changes on the tree. ``space.tree()`` also checks that the indexes agree with it."""

from __future__ import annotations

import pytest

import nu
import nustd.kv as kv
from nuspace import (
    ROOT,
    Exists,
    Missing,
    Refused,
    Space,
    add,
    attach,
    del_attribute,
    detach,
    edit,
    init_space,
    make,
    set_attribute,
)


@pytest.fixture
async def ids(space):
    """``team`` with ``ideas`` and ``helper``, by name."""
    team = await space.made(add, ROOT, "team")
    ideas = await space.made(add, team, "ideas")
    helper = await space.made(add, team, "helper")
    return {"team": team, "ideas": ideas, "helper": helper}


async def order(space, parent=ROOT):
    tree = await space.tree()
    return list(tree if parent == ROOT else tree[parent])


async def test_init_makes_root_once_and_refuses_another_format(space):
    await space.run(edit(ROOT, name="home") >> init_space())
    assert await space.run(kv.atomic(Space.nodes[ROOT].name)) == "home"
    assert await space.tree() == {}
    await space.run(kv.atomic(Space.info.format.set(2)))
    with pytest.raises(Refused, match="format 2"):
        await space.run(init_space())


async def test_a_cell_is_made_detached_then_named_and_attached(space):
    id = await space.made(make)
    assert await space.tree() == {}
    with pytest.raises(Refused, match="no name"):
        await space.run(attach(id, ROOT))
    await space.run(edit(id, name="draft") >> attach(id, ROOT))
    assert await space.tree() == {"draft": {}}


async def test_add_sets_everything_and_its_id_feeds_the_next_add(space):
    await space.run(
        nu.let(
            lambda new: (
                add(ROOT, "team", cls=["web"], attributes={"icon": "bot"}, into=new)
                >> add(new, "ideas")
            ),
            new="",
        )
    )
    assert await space.tree() == {"team": {"ideas": {}}}
    team = kv.atomic(Space.nodes[Space.indexes.by_name[ROOT].ids["team"]])
    assert await space.run(team) == {"name": "team", "cls": ["web"], "attributes": {"icon": "bot"}}


async def test_add_reads_its_arguments_before_it_makes_the_cell(space):
    await space.run(add(ROOT, nu.Str("cell-") + nu.str(Space.nodes.len())))
    assert await space.tree() == {"cell-1": {}}


async def test_edit_leaves_alone_what_is_not_given(space, ids):
    helper = ids["helper"]
    await space.run(edit(helper, cls=["web"], attributes={"icon": "bot", "owner": "gor"}))
    await space.run(edit(helper, name="aide", attributes={"title": "Notes v1.2"}))
    assert await space.run(kv.atomic(Space.nodes[helper])) == {
        "name": "aide",
        "cls": ["web"],
        "attributes": {"title": "Notes v1.2"},
    }
    assert await order(space, "team") == ["ideas", "aide"]


async def test_one_attribute_is_set_or_removed_alone(space, ids):
    team = ids["team"]
    await space.run(edit(team, attributes={"icon": "bot", "size": 1}))
    await space.run(set_attribute(team, "size", {"w": 1}) >> set_attribute(team, "owner", None))
    await space.run(del_attribute(team, "icon") >> del_attribute(team, "icon"))
    attributes = kv.atomic(Space.nodes[team].attributes)
    assert await space.run(attributes) == {"size": {"w": 1}, "owner": None}
    for name in ("a b", "class"):
        for change in (set_attribute(team, name, 1), del_attribute(team, name)):
            with pytest.raises(Refused, match=name):
                await space.run(change)


async def test_only_a_cell_with_no_parent_can_lose_its_name(space, ids):
    with pytest.raises(Refused, match="needs a name"):
        await space.run(edit(ids["team"], name=None))
    await space.run(detach(ids["team"]) >> edit(ids["team"], name=None) >> edit(ROOT, name=None))
    assert not await space.run(kv.atomic(Space.nodes[ids["team"]].name.exists()))


async def test_attach_reorders_among_siblings(space, ids):
    team, ideas, helper = ids.values()
    notes = await space.made(add, team, "notes", after=ideas)
    assert await order(space, "team") == ["ideas", "notes", "helper"]
    await space.run(attach(helper, team, first=True))
    assert await order(space, "team") == ["helper", "ideas", "notes"]
    await space.run(attach(helper, team, before=notes))
    assert await order(space, "team") == ["ideas", "helper", "notes"]
    await space.run(attach(ideas, team))
    assert await order(space, "team") == ["helper", "notes", "ideas"]
    with pytest.raises(TypeError):
        attach(helper, team, before=notes, after=ideas)


async def test_attach_moves_a_cell_with_its_subtree(space, ids):
    other = await space.made(add, ROOT, "other")
    await space.run(attach(ids["team"], other))
    assert await space.tree() == {"other": {"team": {"ideas": {}, "helper": {}}}}


async def test_detach_and_attach_again_keep_the_subtree(space, ids):
    await space.run(detach(ids["team"]) >> detach(ids["team"]))
    assert await space.tree() == {}
    await space.run(attach(ids["team"], ROOT))
    assert await space.tree() == {"team": {"ideas": {}, "helper": {}}}


async def test_a_taken_name_is_refused(space, ids):
    before = await space.tree()
    loose = await space.made(make)
    await space.run(edit(loose, name="ideas"))
    for change in (
        add(ids["team"], "ideas"),
        edit(ids["helper"], name="ideas"),
        attach(loose, ids["team"]),
    ):
        with pytest.raises(Exists, match="ideas is taken"):
            await space.run(change)
    assert await space.tree() == before


async def test_root_cycles_and_foreign_siblings_are_refused(space, ids):
    team, ideas, helper = ids.values()
    before = await space.tree()
    for change in (
        attach(ROOT, team),
        detach(ROOT),
        attach(team, team),
        attach(team, ideas),
        attach(ideas, ROOT, after=helper),
        attach(ideas, team, after=ideas),
    ):
        with pytest.raises(Refused):
            await space.run(change)
    assert await space.tree() == before


async def test_a_cell_that_does_not_exist_is_missing(space, ids):
    for change in (
        attach("nope", ROOT),
        attach(ids["team"], "nope"),
        attach(ids["team"], ROOT, before="nope"),
        detach("nope"),
        edit("nope", name="x"),
        set_attribute("nope", "x", 1),
        del_attribute("nope", "x"),
        add("nope", "x"),
    ):
        with pytest.raises(Missing, match="no cell nope"):
            await space.run(change)


@pytest.mark.parametrize(
    "slots",
    [
        {"name": "a b"},
        {"name": ""},
        {"cls": "web"},
        {"cls": ["a.b"]},
        {"attributes": {"a b": 1}},
        {"attributes": {"class": 1}},
    ],
)
async def test_what_is_no_slug_is_refused(space, ids, slots):
    with pytest.raises(Refused):
        await space.run(edit(ids["team"], **slots))


async def test_changes_in_one_atomic_all_land_or_none(space, ids):
    nodes = kv.atomic(Space.nodes.len())
    before = await space.run(nodes)
    with pytest.raises(Exists):
        await space.run(kv.atomic(add(ROOT, "a") >> add(ROOT, "team")))
    assert await space.run(nodes) == before
    assert await order(space) == ["team"]
    await space.run(kv.atomic(add(ROOT, "a") >> add(ROOT, "b")))
    assert await order(space) == ["team", "a", "b"]
