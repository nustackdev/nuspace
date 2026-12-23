"""The three watches: what wakes each one, and what does not."""

from __future__ import annotations

import pytest

import nu
import nustd.kv as kv
from nuspace import ROOT, Cell, Missing, Space, add, attach, detach, edit, init_space, set_attribute


#: How long a subscription gets to open, and a notice to arrive.
SETTLE = 0.05

TEAM, IDEAS, HELPER = (Cell.from_path(p) for p in ("/team", "/team/ideas", "/team/helper"))


class Log(nu.Shape):
    """What was told: a name per notice, and ``None`` before each change."""

    told = nu.ListRef.slot(object)


async def heard(watch, *changes):
    """The names of the cells ``watch`` tells of, per change, over ``/team`` with two cells and ``/other``."""
    ctx = nu.Context().bind(dict, {}, Log)
    made = add(ROOT, "team") >> add(ROOT, "other") >> add(TEAM, "ideas") >> add(TEAM, "helper")
    driver = Log.told.set([]) >> nu.Delay(SETTLE)
    for change in changes:
        driver = driver >> Log.told.append(None) >> change >> nu.Delay(SETTLE)
    flow = nu.ReactEvery(watch, lambda id: Log.told.append(Cell.from_id(id).name))
    program = init_space() >> made >> nu.Delay(SETTLE) >> (flow & driver)
    await nu.arun(nu.With(kv.memory_navigator(tags=(Space,)), body=program), ctx)
    notices = []
    for name in (await nu.arun(Log.told, ctx))[0]:
        if name is None:
            notices.append(set())
        else:
            notices[-1].add(name)
    return notices


async def test_on_change_tells_of_name_class_and_attributes():
    assert await heard(
        IDEAS.on_change(),
        edit(IDEAS, cls=["web"]),
        set_attribute(IDEAS, "icon", "bot"),
        edit(IDEAS, name="plans"),
        edit(TEAM, name="crew"),
        edit(Cell.from_path("/crew/helper"), cls=["web"]),
        attach(Cell.from_path("/crew/plans"), ROOT),
    ) == [{"ideas"}, {"ideas"}, {"plans"}, set(), set(), set()]


async def test_on_entry_change_tells_of_its_own_place_and_goes_along():
    moved = Cell.from_path("/other/ideas")
    assert await heard(
        IDEAS.on_entry_change(),
        attach(IDEAS, TEAM),
        attach(HELPER, TEAM, first=True),
        add(TEAM, "new", first=True),
        edit(HELPER, name="aide"),
        attach(TEAM, Cell.from_path("/other")),
        attach(TEAM.at("/other/team/ideas"), Cell.from_path("/other")),
        attach(moved, Cell.from_path("/other"), first=True),
        edit(moved, cls=["x"]),
        detach(moved),
    ) == [{"ideas"}, set(), set(), set(), set(), {"ideas"}, {"ideas"}, set(), {"ideas"}]


async def test_on_children_change_tells_which_child():
    assert await heard(
        TEAM.on_children_change(),
        add(TEAM, "new"),
        attach(HELPER, TEAM, first=True),
        edit(HELPER, name="aide", cls=["web"]),
        edit(TEAM, cls=["board"]),
        add(IDEAS, "deeper"),
        attach(IDEAS, Cell.from_path("/other")),
        attach(Cell.from_path("/other/ideas"), TEAM),
        detach(IDEAS),
        add(ROOT, "far"),
    ) == [{"new"}, {"helper"}, set(), set(), set(), {"ideas"}, {"ideas"}, {"ideas"}, set()]


async def test_a_watch_on_no_cell_is_missing():
    with pytest.raises(Missing, match="no cell at /nope"):
        await heard(Cell.from_path("/nope").on_change())
