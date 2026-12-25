"""The three watches: what wakes each one, and what does not.

Most tests open the subscription itself and wait until every notice of a commit
is delivered, so "nothing came" needs no sleep.
"""

from __future__ import annotations

import asyncio

import pytest
from cell_model import PATIENCE, Held

import nu
import nustd.kv as kv
from nuspace.cell import Cell, add, attach, del_attribute, detach, edit, make, set_attribute
from nuspace.errors import Exists, Missing, Refused
from nuspace.store import ROOT


pytestmark = pytest.mark.timeout(60)

BOTH = pytest.mark.parametrize("cells", ["memory", "sqlite"], indirect=True)

WATCHES = {
    "itself": Cell.on_change,
    "entry": Cell.on_entry_change,
    "children": Cell.on_children_change,
}


@pytest.fixture
def ids(cells):
    """``/team`` with ``ideas``, ``helper`` and ``last``, ``/other``, and ``loose``, detached."""
    team = cells.made(add, ROOT, "team")
    ids = {
        "root": ROOT,
        "team": team,
        "ideas": cells.made(add, team, "ideas", cls=["web"], attributes={"n": 1}),
        "helper": cells.made(add, team, "helper"),
        "last": cells.made(add, team, "last"),
        "other": cells.made(add, ROOT, "other"),
        "loose": cells.made(make),
    }
    cells.run_sync(edit(ids["loose"], name="loose"))
    return ids


@pytest.fixture
def told(cells, ids):
    """Run a change. Yields what every watch on every cell was told of it, as ``watch cell > cell``."""
    names, heard = {id: name for name, id in ids.items()}, []

    async def told(change, refused=None):
        if not heard:
            heard.append("open")
            for what, watch in WATCHES.items():
                for name, id in ids.items():
                    await cells.listen(
                        watch(Cell(id)),
                        lambda got, at=f"{what} {name}": heard.append(f"{at} > {names.get(got)}"),
                    )
        heard[1:] = []
        if refused:
            with pytest.raises(refused):
                await cells.run(change(ids))
        else:
            await cells.run(change(ids))
        cells.settle()
        return set(heard[1:])

    return told


def entry(cell, *parents):
    """What is told when ``cell`` changes its place under or between ``parents``."""
    return {f"entry {cell} > {cell}", *(f"children {parent} > {cell}" for parent in parents)}


WAKES = {
    # a cell itself
    "name": (lambda c: edit(c["ideas"], name="plans"), {"itself ideas > ideas"}),
    "class": (lambda c: edit(c["ideas"], cls=["x"]), {"itself ideas > ideas"}),
    "no class": (lambda c: edit(c["ideas"], cls=[]), {"itself ideas > ideas"}),
    "attributes": (lambda c: edit(c["ideas"], attributes={"m": 2}), {"itself ideas > ideas"}),
    "no attributes": (lambda c: edit(c["ideas"], attributes={}), {"itself ideas > ideas"}),
    "set attribute": (lambda c: set_attribute(c["ideas"], "n", 2), {"itself ideas > ideas"}),
    "new attribute": (lambda c: set_attribute(c["ideas"], "m", 2), {"itself ideas > ideas"}),
    "del attribute": (lambda c: del_attribute(c["ideas"], "n"), {"itself ideas > ideas"}),
    "a parent's name": (lambda c: edit(c["team"], name="crew"), {"itself team > team"}),
    "root's name": (lambda c: edit(ROOT, name="home"), {"itself root > root"}),
    "a detached cell": (lambda c: edit(c["loose"], name=None), {"itself loose > loose"}),
    # where it is
    "move": (lambda c: attach(c["ideas"], c["other"]), entry("ideas", "team", "other")),
    "move below itself": (lambda c: attach(c["last"], c["ideas"]), entry("last", "team", "ideas")),
    "move a subtree": (lambda c: attach(c["team"], c["other"]), entry("team", "root", "other")),
    "to the end": (lambda c: attach(c["ideas"], c["team"]), entry("ideas", "team")),
    "to the start": (lambda c: attach(c["last"], c["team"], first=True), entry("last", "team")),
    "before": (lambda c: attach(c["last"], c["team"], before=c["helper"]), entry("last", "team")),
    "after": (lambda c: attach(c["ideas"], c["team"], after=c["helper"]), entry("ideas", "team")),
    "detach": (lambda c: detach(c["ideas"]), entry("ideas", "team")),
    "detach a subtree": (lambda c: detach(c["team"]), entry("team", "root")),
    "attach": (lambda c: attach(c["loose"], c["team"]), entry("loose", "team")),
    "into a detached cell": (
        lambda c: attach(c["ideas"], c["loose"]),
        entry("ideas", "team", "loose"),
    ),
    "new cell": (lambda c: add(c["team"], "x", cls=["a"], first=True), {"children team > None"}),
    # both
    "together": (
        lambda c: kv.atomic(attach(c["ideas"], c["other"]) >> edit(c["ideas"], name="x")),
        {"itself ideas > ideas"} | entry("ideas", "team", "other"),
    ),
    # nothing
    "make": (lambda c: make(), set()),
    "the name it has": (lambda c: edit(c["ideas"], name="ideas"), set()),
    "an edit of nothing": (lambda c: edit(c["ideas"]), set()),
    "del no attribute": (lambda c: del_attribute(c["ideas"], "zip"), set()),
    "detach a detached one": (lambda c: detach(c["loose"]), set()),
}


@pytest.mark.parametrize("change", WAKES)
async def test_a_change_wakes_exactly_those_it_is_about(told, change):
    change, wakes = WAKES[change]
    assert await told(change) == wakes


@BOTH
@pytest.mark.parametrize(
    ("change", "why"),
    [
        (lambda c: attach(c["team"], c["ideas"]), Refused),
        (lambda c: detach(ROOT), Refused),
        (lambda c: detach("nope"), Missing),
        (lambda c: edit(c["ideas"], name="helper", cls=["x"]), Exists),
        (lambda c: add(c["team"], "ideas"), Exists),
        (lambda c: set_attribute(c["ideas"], "class", 1), Refused),
        (
            lambda c: kv.atomic(edit(c["ideas"], cls=[]) >> detach(c["helper"]) >> detach(ROOT)),
            Refused,
        ),
    ],
)
async def test_a_refused_change_wakes_nobody(told, change, why):
    assert await told(change, refused=why) == set()
    assert await told(lambda c: detach(c["ideas"])) == entry("ideas", "team")


@BOTH
async def test_a_watch_goes_along_with_its_cell(told):
    """Moved, renamed, detached, changed while detached, and back: each is told."""
    ideas = {"itself ideas > ideas"}
    for change, wakes in (
        (lambda c: attach(c["ideas"], c["other"]), entry("ideas", "team", "other")),
        (lambda c: edit(c["ideas"], name="plans"), ideas),
        (lambda c: detach(c["ideas"]), entry("ideas", "other")),
        (lambda c: edit(c["ideas"], cls=["x"]), ideas),
        (lambda c: attach(c["helper"], c["ideas"]), entry("helper", "team", "ideas")),
        (lambda c: attach(c["ideas"], c["team"]), entry("ideas", "team")),
        (lambda c: detach(c["team"]), entry("team", "root")),
        (lambda c: attach(c["last"], c["ideas"]), entry("last", "team", "ideas")),
        (lambda c: detach(c["helper"]), entry("helper", "ideas")),
    ):
        assert await told(change) == wakes


@BOTH
async def test_a_watch_by_path_stays_with_the_cell_it_led_to(cells, ids):
    path, heard = Cell.from_path("/team/ideas"), []
    await cells.listen(path.on_change(), heard.append)
    await cells.run(edit(ids["ideas"], name="plans") >> edit(ids["helper"], name="ideas"))
    cells.settle()
    heard.clear()
    await cells.run(edit(path, cls=["x"]))
    cells.settle()
    assert heard == []
    await cells.run(edit(ids["ideas"], cls=["x"]))
    cells.settle()
    assert set(heard) == {ids["ideas"]}


async def test_a_watch_opened_again_follows_the_path(cells, ids):
    path = Cell.from_path("/team/ideas")
    await cells.run(edit(ids["ideas"], name="plans") >> edit(ids["helper"], name="ideas"))
    heard = []
    await cells.listen(path.on_change(), heard.append)
    await cells.run(edit(ids["ideas"], cls=["x"]) >> edit(ids["helper"], cls=["x"]))
    cells.settle()
    assert set(heard) == {ids["helper"]}


@BOTH
async def test_every_child_that_came_in_one_commit_is_told(cells, ids):
    heard = []
    await cells.listen(Cell(ids["other"]).on_children_change(), heard.append)
    many = nu.ForRangeDo(0, 200, lambda n: add(ids["other"], nu.Str("n") + nu.str(n)))
    await cells.run(kv.atomic(many))
    cells.settle()
    assert set(heard) == set(await cells.run(Cell(ids["other"]).children().to_list()))
    assert len(set(heard)) == 200


@BOTH
async def test_a_notice_comes_after_its_change_is_done(cells, ids):
    ideas, seen = Cell(ids["ideas"]), []
    await cells.listen(
        ideas.on_change(), lambda id: seen.append(cells.run_sync(Cell(id).attributes))
    )
    for n in range(10):
        await cells.run(set_attribute(ideas, "n", n))
        cells.settle()
        assert seen[-1] == {"n": n}


@pytest.mark.parametrize("watch", WATCHES)
@pytest.mark.parametrize(
    ("cell", "where"),
    [
        (Cell.from_path("/nope"), "at /nope: no nope in root"),
        (Cell.from_path("/team").at("a/b"), "at a/b: no a in "),
        (Cell(ROOT).parent(), "at ..: no .. in root"),
        (Cell.from_id("nope"), "nope"),
        (Cell("nope"), "nope"),
        (Cell.from_path(Cell.from_path("/nope").name), "at the path <NULL "),
    ],
)
async def test_a_watch_on_no_cell_is_missing(cells, ids, watch, cell, where):
    with pytest.raises(Missing) as missing:
        await cells.run(WATCHES[watch](cell))
    assert str(missing.value).startswith(f"no cell {where}")


# --- in a program ---


async def until(cells, condition, meanwhile=None):
    """Return once ``condition`` holds, a term asked again and again, with ``meanwhile`` run between."""

    async def ask():
        while not await cells.run(condition):
            if meanwhile is not None:
                await cells.run(meanwhile)
            await asyncio.sleep(0.005)

    await asyncio.wait_for(ask(), PATIENCE)


@pytest.fixture
async def runs(cells):
    """Start a program beside the test. It is cancelled at the end, and may not have failed."""
    tasks = []
    yield lambda program: tasks.append(asyncio.create_task(cells.run(program)))
    failed = [task.exception() for task in tasks if task.done()]
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    assert not failed


@BOTH
async def test_react_every_hands_on_the_id_of_what_changed(cells, ids, runs):
    log = Held.log
    await cells.run(log.set([]))
    heard = lambda id: nu.IfDo(log.contains(id).not_(), log.append(id))  # noqa: E731
    runs(nu.ReactEvery(Cell.from_path("/team").on_children_change(), heard))
    # Nothing tells when the subscription is open, so change until it is heard.
    await until(cells, log.contains(ids["ideas"]), meanwhile=attach(ids["ideas"], ids["team"]))
    await cells.run(edit(ids["helper"], cls=["x"]) >> detach(ids["last"]))
    await until(cells, log.contains(ids["last"]))
    assert await cells.run(log) == [ids["ideas"], ids["last"]]


@BOTH
async def test_reconcile_ends_on_the_state_as_it_is(cells, ids, runs):
    """It subscribes, then looks. So no change falls in between, whenever it is made."""
    other = Cell.from_path("/other")
    runs(nu.Reconcile(other.on_children_change(), Held.log.set(other.children().to_list())))
    for name in "abcdef":
        await cells.run(add(ids["other"], name))
        await asyncio.sleep(0)
    children = await cells.run(other.children().to_list())
    assert len(children) == 6
    await until(cells, Held.log.fallback([]) == children)


@BOTH
async def test_wait_until_wakes_when_the_cell_matches(cells, ids):
    ideas = Cell.from_path("/team/ideas")
    waiting = asyncio.create_task(cells.run(nu.WaitUntil(ideas.on_change(), ideas.matches(".go"))))
    await cells.run(set_attribute(ideas, "n", 2))
    await asyncio.sleep(0.02)
    assert not waiting.done()
    await cells.run(edit(ideas, cls=["go"]))
    await asyncio.wait_for(waiting, PATIENCE)
