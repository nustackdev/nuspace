"""``attach`` and ``detach``: where a cell is."""

from __future__ import annotations

import pytest

import nu
import nustd.kv as kv
from nuspace.cell import Cell, add, attach, detach, edit, make
from nuspace.errors import Exists, Refused
from nuspace.store import ROOT, Space


@pytest.fixture
async def abc(space):
    """``a``, ``b`` and ``c`` under root, and ``x`` with one cell in it. By name."""
    ids = {name: await space.made(add, ROOT, name) for name in "abcx"}
    return ids | {"in-x": await space.made(add, ids["x"], "in-x")}


def told(ids, place):
    """``place`` with ids for names."""
    return {side: ids.get(cell, cell) for side, cell in place.items()}


# --- moving ---


async def test_attach_puts_a_detached_cell_under_a_parent(space, ids):
    stored, loose = await space.stored(), await space.made(make)
    await space.run(edit(loose, name="loose") >> attach(loose, ids["team"]))
    stored["nodes"][loose] = {"name": "loose", "cls": [], "attributes": {}}
    stored["entries"][loose] = {"children": []}
    stored["entries"][ids["team"]]["children"].append(loose)
    stored["indexes"]["parents"][loose] = ids["team"]
    stored["indexes"]["by_name"][loose] = {"ids": {}}
    stored["indexes"]["by_name"][ids["team"]]["ids"]["loose"] = loose
    assert await space.stored() == stored


async def test_moving_a_cell_brings_its_subtree(space, ids):
    other = await space.made(add, ROOT, "other")
    await space.run(add(ids["ideas"], "deep") >> attach(ids["team"], other))
    assert await space.tree() == {"other": {"team": {"ideas": {"deep": {}}, "helper": {}}}}


async def test_moving_a_cell_changes_its_entry_and_no_node(space, ids):
    stored, ideas = await space.stored(), ids["ideas"]
    await space.run(attach(ideas, ROOT))
    stored["entries"][ids["team"]]["children"].remove(ideas)
    del stored["indexes"]["by_name"][ids["team"]]["ids"]["ideas"]
    stored["entries"][ROOT]["children"].append(ideas)
    stored["indexes"]["by_name"][ROOT]["ids"]["ideas"] = ideas
    stored["indexes"]["parents"][ideas] = ROOT
    assert await space.stored() == stored


async def test_a_name_is_free_again_once_its_cell_has_moved_away(space, ids):
    await space.run(attach(ids["ideas"], ROOT) >> add(ids["team"], "ideas"))
    assert await space.tree() == {"team": {"helper": {}, "ideas": {}}, "ideas": {}}


# --- places ---


@pytest.mark.parametrize(
    ("cell", "place", "order"),
    [
        ("a", {}, "bcxa"),
        ("x", {}, "abcx"),
        ("c", {"first": True}, "cabx"),
        ("a", {"first": True}, "abcx"),
        ("a", {"first": False}, "bcxa"),
        ("c", {"before": "a"}, "cabx"),
        ("a", {"before": "c"}, "bacx"),
        ("a", {"before": "b"}, "abcx"),
        ("a", {"after": "x"}, "bcxa"),
        ("x", {"after": "a"}, "axbc"),
        ("b", {"after": "a"}, "abcx"),
        ("in-x", {}, ["a", "b", "c", "x", "in-x"]),
        ("in-x", {"first": True}, ["in-x", "a", "b", "c", "x"]),
        ("in-x", {"before": "b"}, ["a", "in-x", "b", "c", "x"]),
        ("in-x", {"after": "b"}, ["a", "b", "in-x", "c", "x"]),
    ],
)
async def test_attach_puts_the_cell_last_or_where_it_is_told(space, abc, cell, place, order):
    await space.run(attach(abc[cell], ROOT, **told(abc, place)))
    assert list(await space.tree()) == list(order)


async def test_first_works_under_a_parent_with_no_children(space, abc):
    await space.run(attach(abc["a"], abc["in-x"], first=True))
    assert await space.tree() == {"b": {}, "c": {}, "x": {"in-x": {"a": {}}}}


@pytest.mark.parametrize("op", [attach, add])
@pytest.mark.parametrize(
    "place",
    [
        {"first": True, "before": "c"},
        {"first": False, "after": "c"},
        {"before": "c", "after": "c"},
        {"first": True, "before": "c", "after": "c"},
    ],
)
def test_more_than_one_place_is_an_error_at_build(op, place):
    with pytest.raises(TypeError, match=f"^a cell has one place, not both {' and '.join(place)}$"):
        op("a", "b", **place)


@pytest.mark.parametrize("side", ["before", "after"])
@pytest.mark.parametrize("sibling", ["a", "in-x", ROOT, "loose"])
async def test_a_place_is_next_to_another_child_of_the_parent(space, abc, side, sibling):
    abc["loose"] = await space.made(make)
    at = abc.get(sibling, sibling)
    reason = f"^{at} is not another child of root$"
    await space.refused(attach(abc["a"], ROOT, **{side: at}), Refused, reason)


@pytest.mark.parametrize("side", ["before", "after"])
async def test_thousands_of_inserts_in_one_gap_stay_in_order(space, side):
    count = 2000
    left, right = [await space.made(add, ROOT, name) for name in ("left", "right")]
    place = {"before": right} if side == "before" else {"after": left}

    def insert(number):
        return add(ROOT, nu.Str("n") + nu.str(number), **place)

    await space.run(kv.atomic(nu.ForRangeDo(0, count, insert)))
    middle = [f"n{number}" for number in range(count)]
    if side == "after":
        middle.reverse()
    assert list(await space.tree()) == ["left", *middle, "right"]


async def test_two_cells_can_be_swapped_many_times(space, abc):
    a, b, c = abc["a"], abc["b"], abc["c"]
    swap = attach(b, ROOT, before=a) >> attach(a, ROOT, before=b)
    ends = attach(c, ROOT, first=True) >> attach(c, ROOT)
    await space.run(kv.atomic(nu.ForRangeDo(0, 300, lambda _: swap >> ends)))
    assert list(await space.tree()) == ["a", "b", "x", "c"]


# --- detaching ---


async def test_detach_takes_out_the_entry_and_leaves_the_node(space, ids):
    stored, team = await space.stored(), ids["team"]
    await space.run(detach(team))
    stored["entries"][ROOT]["children"].remove(team)
    del stored["indexes"]["by_name"][ROOT]["ids"]["team"]
    del stored["indexes"]["parents"][team]
    stored["indexes"]["detached"][team] = True
    assert await space.stored() == stored
    assert await space.tree() == {}


async def test_detaching_a_detached_cell_changes_nothing(space, ids):
    await space.run(detach(ids["team"]))
    stored = await space.stored()
    await space.run(detach(ids["team"]))
    assert await space.stored() == stored


async def test_attaching_a_detached_cell_again_brings_back_the_subtree(space, ids):
    stored = await space.stored()
    await space.run(detach(ids["team"]) >> attach(ids["team"], ROOT))
    assert await space.stored() == stored


async def test_the_name_of_a_detached_cell_is_free(space, ids):
    await space.run(detach(ids["ideas"]) >> add(ids["team"], "ideas"))
    assert await space.tree() == {"team": {"helper": {}, "ideas": {}}}
    reason = f"^the name ideas is taken in {ids['team']}$"
    await space.refused(attach(ids["ideas"], ids["team"]), Exists, reason)


async def test_a_detached_subtree_is_changed_like_any_other(space, ids):
    team, ideas, helper = ids.values()
    await space.run(detach(team))
    await space.run(attach(helper, ideas) >> add(team, "new", first=True) >> edit(ideas, name="i"))
    await space.refused(attach(team, helper), Refused, "is inside")
    await space.refused(edit(ideas, name="new"), Exists, "is taken")
    assert await space.tree() == {}
    await space.run(attach(team, ROOT))
    assert await space.tree() == {"team": {"new": {}, "i": {"helper": {}}}}


async def test_a_cell_can_move_out_of_a_detached_subtree(space, ids):
    await space.run(detach(ids["team"]) >> attach(ids["ideas"], ROOT))
    assert await space.tree() == {"ideas": {}}
    assert set((await space.stored())["indexes"]["detached"]) == {ids["team"]}


# --- refusals ---


async def test_root_is_never_attached_or_detached(space, ids):
    await space.run(edit(ROOT, name="home"))
    await space.refused(attach(ROOT, ids["team"]), Refused, "^root can't be attached$")
    await space.refused(detach(ROOT), Refused, "^root can't be detached$")


async def test_a_cell_never_goes_inside_itself(space, ids):
    team, ideas = ids["team"], ids["ideas"]
    deep = await space.made(add, ideas, "deep")
    for parent in (team, ideas, deep):
        reason = f"^cell {parent} is inside {team}$"
        await space.refused(attach(team, parent), Refused, reason)


async def test_a_cycle_is_found_from_any_depth(space):
    def deeper(at):
        return nu.ForRangeDo(0, 100, lambda _: add(at, "in", into=at))

    await space.run(kv.atomic(nu.let(deeper, at=ROOT)))
    top, bottom = [await space.run(Cell.from_path("/in" * depth)) for depth in (1, 100)]
    await space.refused(attach(top, bottom), Refused, f"^cell {bottom} is inside {top}$")
    await space.run(detach(top))
    await space.refused(attach(top, bottom), Refused, f"^cell {bottom} is inside {top}$")


async def test_a_taken_name_is_refused_wherever_the_cell_comes_from(space, ids):
    team = ids["team"]
    loose, placed = await space.made(make), await space.made(add, ROOT, "ideas")
    await space.run(edit(loose, name="ideas"))
    for cell in (loose, placed):
        reason = f"^the name ideas is taken in {team}$"
        await space.refused(attach(cell, team), Exists, reason)
        await space.refused(attach(cell, team, before=ids["helper"]), Exists, reason)


async def test_a_detached_cell_that_lost_its_name_needs_one_to_come_back(space, ids):
    team = ids["team"]
    await space.run(detach(team) >> edit(team, name=None))
    await space.refused(attach(team, ROOT), Refused, f"^cell {team} has no name$")
    assert await space.run(Cell(team).children().count()) == 2
    assert await space.run(kv.atomic(Space.nodes[team].name.exists())) is False
