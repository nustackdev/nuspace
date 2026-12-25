"""``set_content``, ``add`` with a Spec, and what a cell says of its content."""

from __future__ import annotations

import pytest

import nu
from nuspace.cell import Cell, add, detach, edit, make, set_content
from nuspace.errors import Refused
from nuspace.store import ROOT


#: No package ``x`` is installed anywhere.
CONTENT = {"spec": "x.agentic.simple", "version": "0.1.0", "args": "{'n': 1}"}


async def content(space, cell):
    """What ``cell`` says it holds."""
    cell = Cell(cell)
    values = nu.Tuple.of(*(v.fallback(None) for v in (cell.spec, cell.version, cell.args)))
    return await space.run(values)


async def users(space, spec):
    """The cells listed under ``spec``."""
    return set((await space.stored())["indexes"]["by_spec"].get(spec, {"ids": {}})["ids"])


# --- set_content ---


async def test_set_content_writes_the_content_and_the_index_and_nothing_else(space, ids):
    stored, cell = await space.stored(), ids["ideas"]
    await space.run(set_content(cell, **CONTENT))
    stored["content"][cell] = CONTENT
    stored["indexes"]["by_spec"][CONTENT["spec"]] = {"ids": {cell: True}}
    assert await space.stored() == stored
    assert await content(space, cell) == tuple(CONTENT.values())


@pytest.mark.parametrize("args", ["", "# \u00e9\nn = 1\n\n{'n': n}\n\n", "not ( Python", "1 / 0"])
async def test_args_are_kept_as_they_are_written_and_not_run(space, ids, args):
    await space.run(set_content(ids["ideas"], "x.a", "1", args))
    assert await content(space, ids["ideas"]) == ("x.a", "1", args)


async def test_no_args_are_an_empty_text(space, ids):
    await space.run(
        set_content(ids["ideas"], "x.a", "1") >> add(ROOT, "x", spec="x.a", version="1")
    )
    for cell in (ids["ideas"], Cell.from_path("/x")):
        assert await content(space, cell) == ("x.a", "1", "")


async def test_the_version_is_the_one_it_was_given(space, ids):
    """``testing.echo`` is installed, in another version."""
    await space.run(set_content(ids["ideas"], "testing.echo", "0.0.1"))
    assert await content(space, ids["ideas"]) == ("testing.echo", "0.0.1", "")


async def test_another_spec_takes_the_place_of_the_first(space, ids):
    ideas, helper = ids["ideas"], ids["helper"]
    await space.run(set_content(ideas, "x.a", "1", "{}") >> set_content(helper, "x.a", "1"))
    assert await users(space, "x.a") == {ideas, helper}
    await space.run(set_content(ideas, "x.b", "2"))
    assert await content(space, ideas) == ("x.b", "2", "")
    assert await users(space, "x.a") == {helper}
    assert await users(space, "x.b") == {ideas}


async def test_the_same_spec_again_replaces_version_and_args(space, ids):
    ideas = ids["ideas"]
    await space.run(set_content(ideas, "x.a", "1", "{}") >> set_content(ideas, "x.a", "2"))
    assert await content(space, ideas) == ("x.a", "2", "")
    assert await users(space, "x.a") == {ideas}


def test_the_same_spec_again_leaves_the_index_alone(traced):
    traced.trace(set_content(ROOT, "x.a", "1"))
    traced.trace(set_content(ROOT, "x.a", "2", "{}"))
    assert {key[0] for key in traced.written} == {"content"}


async def test_root_and_a_detached_cell_can_have_content(space, ids):
    loose = await space.made(make)
    await space.run(set_content(ROOT, "x.a", "1") >> set_content(loose, "x.a", "1"))
    assert await users(space, "x.a") == {ROOT, loose}


async def test_content_stays_when_the_cell_changes(space, ids):
    ideas = ids["ideas"]
    await space.run(set_content(ideas, "x.a", "1") >> edit(ideas, name="x", cls=["web"]))
    await space.run(detach(ideas))
    assert await content(space, ideas) == ("x.a", "1", "")


async def test_a_cell_can_take_over_the_content_of_another(space, ids):
    helper = Cell.from_path("/team/helper")
    held = {"spec": helper.spec, "version": helper.version, "args": helper.args}
    await space.run(set_content(helper, **CONTENT))
    await space.run(set_content(ids["ideas"], **held) >> add(helper, "x", **held))
    for cell in (ids["ideas"], Cell.from_path("/team/helper/x")):
        assert await content(space, cell) == tuple(CONTENT.values())


# --- refused ---


@pytest.mark.parametrize(
    ("wrong", "reason"),
    [
        ({"spec": "echo"}, "^'echo' is not the id of a Spec, <package>.<name>$"),
        ({"spec": ""}, "^'' is not the id of a Spec"),
        ({"spec": "x."}, "is not the id of a Spec"),
        ({"spec": ".a"}, "is not the id of a Spec"),
        ({"spec": "x..a"}, "is not the id of a Spec"),
        ({"spec": "x.a b"}, "is not the id of a Spec"),
        ({"spec": None}, "^None is not the id of a Spec"),
        ({"spec": 1.5}, "^1.5 is not the id of a Spec"),
        ({"version": ""}, "^the version '' is not a text, or is empty$"),
        ({"version": None}, "^the version None is not a text"),
        ({"version": 1}, "^the version 1 is not a text"),
        ({"args": None}, "^the args are of type NoneType, not a text$"),
        ({"args": {"n": 1}}, "^the args are of type dict, not a text$"),
        ({"args": b"{}"}, "^the args are of type bytes, not a text$"),
    ],
)
async def test_what_has_the_wrong_form_is_refused(space, ids, wrong, reason):
    await space.run(set_content(ids["ideas"], "x.a", "1"))
    values = CONTENT | wrong
    for change in (
        set_content(ids["ideas"], **values),
        set_content(ids["helper"], **values),
        add(ROOT, "new", **values),
    ):
        await space.refused(change, Refused, reason)


# --- add ---


async def test_add_with_a_spec_is_add_and_set_content_in_one(space, ids):
    at_once = await space.made(add, ids["ideas"], "x", cls=["web"], first=True, **CONTENT)
    by_hand = await space.made(add, ids["helper"], "x", cls=["web"], first=True)
    await space.run(set_content(by_hand, **CONTENT))
    stored = await space.stored()
    assert stored["nodes"][at_once] == stored["nodes"][by_hand]
    assert stored["content"] == {at_once: CONTENT, by_hand: CONTENT}


@pytest.mark.parametrize(
    "given", [["spec"], ["version"], ["args"], ["spec", "args"], ["version", "args"]]
)
def test_half_a_content_is_a_mistake(given):
    with pytest.raises(TypeError, match=r"^a content is a spec and a version, and args only"):
        add(ROOT, "x", **{name: CONTENT[name] for name in given})
