"""All or nothing: one op, several in one ``atomic``, and what a failure takes with it."""

from __future__ import annotations

import pytest

import nu
import nustd.kv as kv
from nuspace.cell import (
    Cell,
    add,
    attach,
    del_attribute,
    detach,
    edit,
    make,
    set_attribute,
    set_content,
)
from nuspace.errors import Exists, Missing, NuspaceError, Refused
from nuspace.store import ROOT, Space, init_space


TEAM, IDEAS, HELPER = (Cell.from_path(p) for p in ("/team", "/team/ideas", "/team/helper"))

#: An op of each kind that goes through on ``/team`` with ``ideas`` and ``helper``.
GOOD = {
    "make": make(),
    "add": add(TEAM, "new", cls=["web"], attributes={"size": 1}, first=True),
    "attach": attach(IDEAS, ROOT, before=TEAM),
    "detach": detach(IDEAS),
    "edit": edit(IDEAS, name="new", cls=["web"], attributes={"size": 1}),
    "set_attribute": set_attribute(IDEAS, "size", 1),
    "del_attribute": del_attribute(HELPER, "icon"),
    "add with a spec": add(TEAM, "new", spec="x.spec", version="1", args="{}"),
    "set_content": set_content(IDEAS, "x.spec", "1", "{}"),
}

#: Refusals that leave the names in ``GOOD`` alone, some of them after the op has begun to write.
BAD = {
    "missing": (detach("nope"), Missing),
    "exists": (add(ROOT, "team"), Exists),
    "refused": (edit(HELPER, name="fine", cls=["fine"], attributes={"id": 1}), Refused),
    "refused content": (add(TEAM, "fine", spec="x.spec", version="1", args=5), Refused),
}


@pytest.fixture(autouse=True)
async def icon(space, ids):
    await space.run(set_attribute(ids["helper"], "icon", "bot"))


SEVERAL = kv.atomic(add(TEAM, "new") >> detach(IDEAS) >> edit(HELPER, name="ideas"))


@pytest.mark.parametrize("op", [*GOOD.values(), SEVERAL], ids=[*GOOD, "several"])
async def test_an_op_that_breaks_anywhere_writes_nothing(traced, op):
    """The store breaks at the first call of the op, then at the second, and so on to the last."""
    helper = add(TEAM, "helper", attributes={"icon": "bot"})
    traced.trace(add(ROOT, "team") >> add(TEAM, "ideas") >> helper)
    before = await traced.stored()
    for call in range(1, 1000):
        try:
            traced.trace(op, break_at=call)
            break
        except Exception:
            assert not traced.written
        if call % 10 == 0:
            assert await traced.stored() == before
    assert call > 5
    assert await traced.stored() != before


@pytest.mark.parametrize("bad", BAD)
@pytest.mark.parametrize("good", GOOD)
async def test_a_refused_op_takes_those_beside_it_along(space, good, bad):
    good, (bad, error) = GOOD[good], BAD[bad]
    for together in (good >> bad, bad >> good, kv.atomic(good) >> kv.atomic(kv.atomic(bad))):
        await space.refused(kv.atomic(together), error)


async def test_ops_in_one_atomic_all_land(space):
    await space.run(kv.atomic(add(TEAM, "new") >> attach(IDEAS, TEAM.at("new")) >> detach(HELPER)))
    assert await space.tree() == {"team": {"new": {"ideas": {}}}}


async def test_ops_on_their_own_land_one_by_one(space):
    with pytest.raises(Exists):
        await space.run(add(ROOT, "a") >> add(ROOT, "team") >> add(ROOT, "b"))
    assert list(await space.tree()) == ["team", "a"]


async def test_an_op_sees_what_was_written_before_it_in_the_same_atomic(space):
    count = nu.Str("n") + nu.str(Space.nodes.len())
    await space.run(kv.atomic(add(ROOT, count) >> add(ROOT, count) >> edit(TEAM, name="old")))
    assert list(await space.tree()) == ["old", "n4", "n5"]


async def test_a_name_can_be_passed_on_in_one_atomic(space):
    swap = edit(IDEAS, name="tmp") >> edit(HELPER, name="ideas")
    await space.run(kv.atomic(swap >> edit(TEAM.at("tmp"), name="helper")))
    assert await space.tree() == {"team": {"helper": {}, "ideas": {}}}


# --- caught errors ---


async def test_an_error_caught_around_the_atomic_lets_the_program_go_on(space):
    failing = kv.atomic(add(ROOT, "lost") >> detach("nope"))
    await space.run(nu.TryCatch(failing, catch=add(ROOT, "after")))
    assert list(await space.tree()) == ["team", "after"]


@pytest.mark.parametrize("bad", BAD)
async def test_an_error_caught_inside_still_loses_the_whole_atomic(space, bad):
    caught = nu.TryCatch(BAD[bad][0], catch=nu.Noop())
    before = await space.stored()
    with pytest.raises(Exception, match="nothing of it is kept") as raised:
        await space.run(kv.atomic(add(ROOT, "lost") >> caught >> add(ROOT, "lost-too")))
    assert isinstance(raised.value.__cause__, BAD[bad][1])
    assert await space.stored() == before


async def test_one_except_catches_every_refusal(space):
    for op, _ in BAD.values():
        with pytest.raises(NuspaceError):
            await space.run(op)


async def test_an_error_that_is_not_ours_loses_the_atomic_too(space):
    for good in GOOD.values():
        stop = nu.Raise("stop", exc_cls=ZeroDivisionError)
        await space.refused(kv.atomic(good >> stop), ZeroDivisionError, "stop")


async def test_init_space_can_be_part_of_an_atomic(open_store):
    with open_store("memory") as space:
        with pytest.raises(Missing):
            await space.run(kv.atomic(init_space() >> add(ROOT, "a") >> detach("nope")))
        assert not await space.run(kv.atomic(Space.nodes.exists()))
        await space.run(kv.atomic(init_space() >> add(ROOT, "a")))
        assert await space.tree() == {"a": {}}


# --- loops and let ---


async def test_ops_run_in_a_loop(space):
    await space.run(nu.ForRangeDo(0, 5, lambda n: add(TEAM, nu.Str("n") + nu.str(n), first=True)))
    names = ["n4", "n3", "n2", "n1", "n0", "ideas", "helper"]
    assert list((await space.tree())["team"]) == names


async def test_a_loop_in_an_atomic_is_all_or_nothing(space):
    children = TEAM.children().to_list()
    out = nu.ForEachDo(children, lambda id: attach(id, ROOT))
    await space.refused(kv.atomic(out >> detach("nope")), Missing)
    taken = nu.ForEachDo(children, lambda id: edit(id, name="same"))
    await space.refused(kv.atomic(taken), Exists, "the name same is taken")
    await space.run(kv.atomic(out))
    assert await space.tree() == {"team": {}, "ideas": {}, "helper": {}}


async def test_ops_take_what_a_let_holds(space, ids):
    def body(cell, name):
        inner = nu.let(lambda cell: edit(cell, cls=["inner"]), cell=ids["helper"])
        return edit(cell, name=name) >> inner >> attach(cell, ROOT, first=True)

    await space.run(kv.atomic(nu.let(body, cell=IDEAS, name=nu.Str("moved"))))
    assert await space.tree() == {"moved": {}, "team": {"helper": {}}}
    assert await space.run(HELPER.cls) == ["inner"]


async def test_nested_lets_do_not_mix_up_the_arguments_of_ops(space):
    """Every op holds its arguments under the same names, so one inside another must not see them."""

    def twice(cell, parent):
        return add(parent, "x", attributes=nu.Dict.of(at=Cell(cell).name)) >> detach(cell)

    await space.run(nu.let(twice, cell=IDEAS, parent=HELPER))
    assert await space.tree() == {"team": {"helper": {"x": {}}}}
    assert await space.run(HELPER.at("x").attributes) == {"at": "ideas"}
