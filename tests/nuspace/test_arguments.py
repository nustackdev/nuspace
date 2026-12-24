"""What every op does with its arguments: in which forms they come, and when they are read."""

from __future__ import annotations

import pytest

import nu
import nustd.kv as kv
from nuspace import (
    ROOT,
    Cell,
    Missing,
    Refused,
    Space,
    add,
    attach,
    del_attribute,
    detach,
    edit,
    init_space,
    set_attribute,
    set_content,
)


#: A cell that is not there, so all that is read from it is NULL.
NOTHING = Cell.from_path("/nope")

#: Each op with all it can take. ``c`` is ``helper`` and ``s`` makes a text.
OPS = {
    "add": lambda c, ideas, team, s: add(ideas, s("new"), cls=["web"], attributes={"size": 1}),
    "add before": lambda c, ideas, team, s: add(team, s("new"), before=c),
    "attach": lambda c, ideas, team, s: attach(c, ideas, first=True),
    "attach after": lambda c, ideas, team, s: attach(c, ROOT, after=team),
    "detach": lambda c, ideas, team, s: detach(c),
    "edit": lambda c, ideas, team, s: edit(c, name=s("new"), cls=["web"]),
    "set_attribute": lambda c, ideas, team, s: set_attribute(c, s("size"), s("big")),
    "del_attribute": lambda c, ideas, team, s: del_attribute(c, s("icon")),
    "add with a spec": lambda c, ideas, team, s: add(
        c, s("new"), spec=s("x.spec"), version=s("1"), args=s("{'n': 1}")
    ),
    "set_content": lambda c, ideas, team, s: set_content(c, s("x.spec"), s("1"), s("{'n': 1}")),
}

CELL_FORMS = {
    "by id": lambda id, path: Cell.from_id(id),
    "by path": lambda id, path: Cell.from_path(path),
    "by steps": lambda id, path: Cell.from_id(ROOT).at(path[1:] or "."),
    "by a term": lambda id, path: Cell(nu.Str(id) + ""),
}


@pytest.fixture
async def helper(space, ids):
    await space.run(set_attribute(ids["helper"], "icon", "bot"))
    return ids["helper"]


def shape(stored):
    """The nodes, the order and the contents in ``stored``, by name: ids differ from space to space."""
    nodes, entries = stored["nodes"], stored["entries"]
    called = {id: node.get("name", id) for id, node in nodes.items()}
    return (
        {called[id]: node for id, node in nodes.items()},
        {called[id]: [called[c] for c in entry["children"]] for id, entry in entries.items()},
        {called[id]: content for id, content in stored["content"].items()},
    )


# --- forms ---


async def after(open_store, op, given, text):
    """What an op leaves of a new space, with each cell as ``given`` makes it."""
    with open_store("memory") as space:
        await space.run(init_space())
        team = await space.made(add, ROOT, "team")
        ideas = await space.made(add, team, "ideas")
        helper = await space.made(add, team, "helper", attributes={"icon": "bot"})
        paths = {helper: "/team/helper", ideas: "/team/ideas", team: "/team"}
        cells = [given(id, path) for id, path in paths.items()]
        await space.run(op(*cells, text))
        return shape(await space.stored())


@pytest.mark.parametrize("form", CELL_FORMS)
@pytest.mark.parametrize("op", OPS)
async def test_cells_and_texts_can_be_terms(open_store, op, form):
    plain = await after(open_store, OPS[op], lambda id, path: id, str)
    terms = await after(open_store, OPS[op], CELL_FORMS[form], lambda text: nu.Str(text) + "")
    assert terms == plain


async def test_class_and_attributes_can_be_terms(space, helper):
    cls = nu.List.of("web", nu.Str("a-") + Cell(helper).name)
    attributes = nu.Dict.of(size=nu.Int(1) + 1, kind=Cell(helper).attributes["icon"])
    await space.run(edit(helper, cls=cls, attributes=attributes) >> add(ROOT, "x", cls=cls))
    assert await space.run(Cell(helper).cls) == ["web", "a-helper"]
    assert await space.run(Cell(helper).attributes) == {"size": 2, "kind": "bot"}
    assert await space.run(Cell.from_path("/x").cls) == ["web", "a-helper"]


async def test_a_cell_can_take_over_what_another_has(space, ids, helper):
    other = Cell(helper)
    await space.run(edit(helper, cls=["web"]))
    await space.run(edit(ids["team"], cls=other.cls, attributes=other.attributes))
    team = await space.run(kv.atomic(Space.nodes[ids["team"]]))
    assert team == {"name": "team", "cls": ["web"], "attributes": {"icon": "bot"}}


async def test_class_and_attributes_can_be_refs_into_a_store(space, ids, helper):
    class Marks(nu.Shape):
        cls = kv.ListRef.slot(str)

    change = edit(ids["team"], cls=Marks.cls, attributes=Space.nodes[helper].attributes)
    marked = kv.atomic(Marks.cls.set(["web", "a"])) >> change
    await space.run(nu.With(kv.memory_navigator(tags=(Marks,)), body=marked))
    assert await space.run(Cell(ids["team"]).cls) == ["web", "a"]
    assert await space.run(Cell(ids["team"]).attributes) == {"icon": "bot"}


async def test_a_stored_dict_is_read_before_anything_is_written(space, ids):
    """The names under ``team`` change with this edit. The attributes are what they were."""
    names = Space.indexes.by_name[ids["team"]].ids
    was = await space.run(kv.atomic(names))
    await space.run(edit(ids["ideas"], name="new", attributes=names))
    assert await space.run(Cell(ids["ideas"]).attributes) == was


@pytest.mark.parametrize("first", [True, False])
async def test_first_can_be_a_term(space, ids, first):
    await space.run(attach(ids["ideas"], ids["team"], first=nu.Int(1) == (1 if first else 2)))
    order = ["ideas", "helper"] if first else ["helper", "ideas"]
    assert list((await space.tree())["team"]) == order


# --- cells that are not there ---


CELL_ARGUMENTS = {
    "attach cell": lambda x: attach(x, ROOT),
    "attach parent": lambda x: attach(Cell.from_path("/team"), x),
    "attach before": lambda x: attach(Cell.from_path("/team"), ROOT, before=x),
    "attach after": lambda x: attach(Cell.from_path("/team"), ROOT, after=x),
    "detach": detach,
    "edit": lambda x: edit(x, name="x"),
    "edit nothing": edit,
    "set_attribute": lambda x: set_attribute(x, "x", 1),
    "del_attribute": lambda x: del_attribute(x, "x"),
    "set_content": lambda x: set_content(x, "x.spec", "1"),
    "add parent": lambda x: add(x, "x"),
    "add before": lambda x: add(ROOT, "x", before=x),
    "add after": lambda x: add(ROOT, "x", after=x),
}


@pytest.mark.parametrize("op", CELL_ARGUMENTS)
async def test_a_cell_that_is_not_there_is_missing(space, ids, op):
    for cell, said in (
        ("nope", "nope"),
        ("", ""),
        (None, "None"),
        (5, "5"),
        (Cell.from_id("nope"), "nope"),
        (Cell("nope"), "nope"),
        (Cell.from_path("/team/nope/deeper"), f"at /team/nope/deeper: no nope in {ids['team']}"),
        (Cell.from_id(ids["team"]).at("../nope"), r"at \.\./nope: no nope in root"),
        (Cell.from_id(ROOT).parent(), r"at \.\.: no \.\. in root"),
    ):
        await space.refused(CELL_ARGUMENTS[op](cell), Missing, f"^no cell {said}$")


# --- NULL ---


@pytest.mark.parametrize(
    ("what", "op"),
    [
        ("name", lambda cell: add(ROOT, NOTHING.name)),
        ("classes", lambda cell: add(ROOT, "x", cls=NOTHING.cls)),
        ("attributes", lambda cell: add(ROOT, "x", attributes=NOTHING.attributes)),
        ("first", lambda cell: add(ROOT, "x", first=NOTHING.name)),
        ("name", lambda cell: edit(cell, name=NOTHING.name)),
        ("classes", lambda cell: edit(cell, cls=NOTHING.cls)),
        ("attributes", lambda cell: edit(cell, attributes=NOTHING.attributes)),
        ("name", lambda cell: set_attribute(cell, NOTHING.name, 1)),
        ("value", lambda cell: set_attribute(cell, "size", NOTHING.name)),
        ("name", lambda cell: del_attribute(cell, NOTHING.name)),
        ("first", lambda cell: attach(cell, ROOT, first=NOTHING.name)),
        ("spec", lambda cell: set_content(cell, NOTHING.spec, "1")),
        ("version", lambda cell: set_content(cell, "x.spec", NOTHING.version)),
        ("args", lambda cell: set_content(cell, "x.spec", "1", NOTHING.args)),
        ("spec", lambda cell: add(ROOT, "x", spec=Cell(cell).spec, version="1")),
    ],
)
async def test_an_argument_that_reads_null_is_refused(space, helper, what, op):
    await space.refused(op(helper), Refused, f"^{what} is missing: ")


# --- read once, and first ---


async def test_an_argument_is_read_once(space, ids):
    read = []

    @nu.host
    def Noted(value):  # noqa: N802
        read.append(value)
        return value

    team, helper = ids["team"], ids["helper"]
    for op, args in (
        (add, {"parent": team, "name": "x", "cls": ["web"], "attributes": {"a": 1}, "first": True}),
        (add, {"parent": team, "name": "y", "before": helper}),
        (attach, {"cell": helper, "parent": ROOT, "after": team}),
        (edit, {"cell": helper, "name": "z", "cls": ["web"], "attributes": {"a": 1}}),
        (set_attribute, {"cell": helper, "name": "size", "value": 1}),
        (del_attribute, {"cell": helper, "name": "size"}),
        (detach, {"cell": helper}),
        (set_content, {"cell": helper, "spec": "x.spec", "version": "1", "args": "{}"}),
        (add, {"parent": team, "name": "w", "spec": "x.spec", "version": "1", "args": "{}"}),
    ):
        read.clear()
        await space.run(op(**{name: Noted(value) for name, value in args.items()}))
        assert sorted(map(repr, read)) == sorted(map(repr, args.values()))


async def test_add_reads_the_space_as_it_was(space):
    count = nu.str(Space.nodes.len())
    await space.run(add(ROOT, nu.Str("after-") + count, attributes=nu.Dict.of(cells=count)))
    assert await space.tree() == {"after-1": {}}
    assert await space.run(Cell.from_path("/after-1").attributes) == {"cells": "1"}


async def test_edit_reads_the_space_as_it_was(space, ids):
    team = Cell.from_path("/team")
    was = nu.Dict.of(was=team.name, path=team.path())
    await space.run(edit(team, name=team.name + "-2", cls=nu.List.of(team.name), attributes=was))
    assert await space.run(kv.atomic(Space.nodes[ids["team"]])) == {
        "name": "team-2",
        "cls": ["team"],
        "attributes": {"was": "team", "path": "/team"},
    }


async def test_attach_reads_the_space_as_it_was(space, ids):
    ideas = Cell.from_path("/team/ideas")
    await space.run(attach(ideas, ideas.parent(), after=ideas.siblings().first()))
    assert await space.tree() == {"team": {"helper": {}, "ideas": {}}}
    await space.run(attach(ideas, ideas.parent().parent(), before=ideas.parent()))
    assert await space.tree() == {"ideas": {}, "team": {"helper": {}}}


async def test_a_term_can_be_run_many_times(space):
    op = add(ROOT, nu.Str("n") + nu.str(Space.nodes.len()))
    for _ in range(3):
        await space.run(op)
    assert await space.tree() == {"n1": {}, "n2": {}, "n3": {}}
