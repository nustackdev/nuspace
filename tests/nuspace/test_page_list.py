"""A Page that is a List: all its Blocks or those that are loaded, by change, in the order of the space."""

from __future__ import annotations

import asyncio
from contextlib import suppress

import pytest
from paged import drew, shown
from testing_specs import Noted, Read
from window import Window, until

import nu
import nuspace
import nustd.kv as kv
from nucell.cell import Cell, add
from nucell.errors import Refused
from nucell.run import Here, Runs, run
from nucell.store import ROOT
from nucell_std.state import state
from nuspace.cell import move
from nuspace.page import arrangement


pytestmark = pytest.mark.timeout(60)

#: Long enough for what should not happen to have happened.
QUIET = 0.4


async def _inside(space, page=None):
    """The children of the Page, Blocks or not."""
    return await space.run(Cell.from_id(page or space.page).children().to_list())


async def _blocks(space, count, spec="yields"):
    return [await space.block(spec) for _ in range(count)]


async def _shows(window, at, *ids):
    await until(lambda: window.lists.get(at) == list(ids), f"{ids}, not {window.lists.get(at)}")


async def _add(window, at, **where):
    """Add a Block there, as the browser asks for it."""
    token = f"t{len(window.commands)}"
    await window.says(at, "membership.add", token=token, recipe="nuspace.markdown", at=where)
    said = await until(lambda: [c for c in window.commands if c.get("token") == token])
    assert not said[0]["error"]
    return said[0]["block"]


async def test_a_list_goes_out_by_change_and_is_the_order_of_the_space(space):
    await space.open("nuspace.list")
    a, b = await _blocks(space, 2)
    async with Window(space.port) as window:
        at = await shown(window, space.page, a, b)
        assert window.changes == [("clear", {}), ("insert", {"ids": [a, b], "after": ""})]
        assert "arrangement.rows" not in window.tree[at]
        window.changes.clear()

        async def changed(*said):
            await until(lambda: len(window.changes) >= len(said))
            assert window.changes == list(said)
            window.changes.clear()

        c = await space.block("yields")
        await changed(("insert", {"ids": [c], "after": b}))
        # Moved elsewhere, as in the sidebar.
        await space.run(move(a, space.page))
        await changed(("insert", {"ids": [a], "after": c}))
        assert window.lists[at] == [b, c, a]
        await space.run(Cell.from_id(b).detach())
        await changed(("remove", {"ids": [b]}))
        # Another name, and one that is no Block, say nothing.
        await space.run(Cell.from_id(a).set_name("other"))
        await space.run(add(space.page, "nested"))
        await asyncio.sleep(QUIET)
        assert window.changes == []


async def test_an_empty_list_shows_and_fills(space):
    await space.open("nuspace.list")
    async with Window(space.port) as window:
        at = await shown(window, space.page)
        assert window.changes == [("clear", {}), ("insert", {"ids": [], "after": ""})]
        # Whoever sees it can type at once, so by then it listens.
        assert (at, "membership.add") in window.watched
        a = await _add(window, at)
        await _shows(window, at, a)
        path = await until(lambda: window.run_of(a, at))
        assert window.tree[path]["cls"] == ["block", "prose"]


async def test_blocks_are_added_moved_removed_and_brought_back_around_a_nested_page(space):
    await space.open("nuspace.list")
    a, b = await _blocks(space, 2)
    (nested,) = await space.run(nuspace.add("nuspace.page", space.page))
    c = await space.block("yields")
    async with Window(space.port) as window:
        at = await shown(window, space.page, a, b, c)
        between = await _add(window, at, after=a)
        top = await _add(window, at, before=a)
        await _shows(window, at, top, a, between, b, c)
        assert await _inside(space) == [top, a, between, b, nested, c]
        # The one it knows of is gone by then: it comes last.
        last = await _add(window, at, after="gone")
        await _shows(window, at, top, a, between, b, c, last)

        # A drag, and two that are moved by key.
        await window.says(at, "arrangement.place", blocks=[a], at={"after": c})
        await _shows(window, at, top, between, b, c, a, last)
        await window.says(at, "arrangement.place", blocks=[c, a], at={"before": b})
        await _shows(window, at, top, between, c, a, b, last)
        assert await _inside(space) == [top, between, c, a, b, nested, last]
        names = await space.run(Cell.from_id(space.page).children().map(lambda c: c.name).to_list())
        assert names == ["markdown-2", "markdown", "b2", "b0", "b1", "page", "markdown-3"]

        # Each comes back where the window had it.
        await window.says(at, "membership.remove", blocks=[c, a, "nope"])
        await _shows(window, at, top, between, b, last)
        await window.says(at, "membership.restore", blocks=[c, a], at={"after": between})
        await _shows(window, at, top, between, c, a, b, last)
        await window.says(at, "membership.remove", blocks=[top])
        await window.says(at, "membership.restore", blocks=[top], at={"before": between})
        await _shows(window, at, top, between, c, a, b, last)
        assert await _inside(space) == [top, between, c, a, b, nested, last]
        # One that somebody put elsewhere meanwhile stays there, and the person hears why.
        await window.says(at, "membership.remove", blocks=[a])
        await _shows(window, at, top, between, c, b, last)
        await space.run(Cell.from_id(nested).append(a))
        await window.says(at, "membership.restore", blocks=[a], at={"after": c})
        said = await until(lambda: [c for c in window.commands if c["op"] == "refused"])
        assert said[0]["error"] == f"cell {a} is somewhere else now"
        assert await space.run(Cell.from_id(a).parent()) == nested


async def test_a_list_that_is_lazy_loads_as_it_is_asked_and_the_rest_only_runs(space):
    await space.open("testing.oldest")
    ids = [await space.block("says", f"args = {{'text': '{nr}'}}") for nr in range(7)]
    async with Window(space.port) as window:
        at = await shown(window, space.page, *ids[:2])
        # All of them run, and each has a node with what it drew.
        while not {*ids} <= {
            *await space.run(Runs.by_state("ok").map(lambda run: run.cell).to_list())
        }:
            await asyncio.sleep(0.05)
        for nr, id in enumerate(ids):
            await drew(window, at, id, said=str(nr))
        # An end with nothing beyond, one that there is none of, and one that comes past what is loaded.
        for edge in ("start", "middle"):
            await window.says(at, "arrangement.near_edge", edge=edge)
        ids.append(await space.block("yields"))
        await asyncio.sleep(QUIET)
        assert window.lists[at] == ids[:2]
        for count in (4, 6, 8):
            await window.says(at, "arrangement.near_edge", edge="end")
            await _shows(window, at, *ids[:count])
        assert window.changes[0] == ("clear", {})
        assert {op for op, _ in window.changes[2:]} == {"insert"}
        # Asked for once more there is none, and then one comes.
        await window.says(at, "arrangement.near_edge", edge="end")
        await asyncio.sleep(QUIET)
        ids.append(await space.block("yields"))
        await _shows(window, at, *ids)


async def test_a_block_that_is_no_longer_loaded_is_there_with_all_it_drew_when_it_is_again(space):
    await space.open("testing.oldest")
    ids = [await space.block("says", f"args = {{'text': '{nr}'}}") for nr in range(5)]
    async with Window(space.port) as window:
        at = await shown(window, space.page, *ids[:2])
        path = await drew(window, at, ids[0], said="0")
        await space.run(move(ids[0], space.page))
        await _shows(window, at, *ids[1:3])
        for count in (4, 5):
            await window.says(at, "arrangement.near_edge", edge="end")
            await _shows(window, at, *[*ids[1:], ids[0]][:count])
        assert await drew(window, at, ids[0], said="0") == path
        # Removed, the next one comes for it, and goes again for one that is back.
        await window.says(at, "membership.remove", blocks=[ids[1]])
        await _shows(window, at, *ids[2:], ids[0])


async def test_a_plain_lazy_list_is_as_long_as_it_is(space):
    await space.open("testing.oldest")
    ids = await _blocks(space, 5)
    async with Window(space.port) as window:
        at = await shown(window, space.page, *ids[:2])
        await space.run(Cell.from_id(ids[0]).detach())
        await _shows(window, at, *ids[1:3])
        await space.run(Cell.from_id(space.page).prepend(ids[0]))
        await _shows(window, at, *ids[:2])


async def test_a_lazy_list_opens_at_a_block_and_loads_at_both_edges(space):
    await space.open("testing.book")
    ids = await _blocks(space, 14)
    await space.run(kv.atomic(state(Read, space.page).last.set(ids[6])))
    near = "arrangement.near_edge"
    async with Window(space.port) as window:
        at = await shown(window, space.page, *ids[6:9])
        assert window.changes == [("clear", {}), ("insert", {"ids": ids[6:9], "after": ""})]
        await window.says(at, near, edge="start")
        await _shows(window, at, *ids[4:9])
        await window.says(at, near, edge="end")
        await _shows(window, at, *ids[4:11])
        # The one it is around goes. The rest stays.
        await space.run(Cell.from_id(ids[6]).detach())
        await until(lambda: ids[6] not in window.lists[at])
        assert {*ids[4:6], *ids[7:10]} <= {*window.lists[at]}
        # What is put at an end is there, and both ends are reached.
        new = await _add(window, at, before=window.lists[at][0])
        await until(lambda: new in window.lists[at])
        for _ in range(4):
            for edge in ("start", "end"):
                await window.says(at, near, edge=edge)
        inside = await _inside(space)
        await _shows(window, at, *inside)
        # Told to open somewhere else while it is open.
        await space.run(kv.atomic(state(Read, space.page).last.set(ids[9])))
        await _shows(window, at, *inside[inside.index(ids[9]) :][:3])


async def test_one_from_its_newest_opens_at_a_block_too(space):
    await space.open("testing.unread")
    ids = await _blocks(space, 9)
    await space.run(kv.atomic(state(Read, space.page).last.set(ids[3])))
    async with Window(space.port) as window:
        at = await shown(window, space.page, *ids[3:])
        await window.says(at, "arrangement.near_edge", edge="start")
        await _shows(window, at, *ids[1:])


async def test_what_comes_to_an_end_of_what_is_loaded_is_there(space):
    for recipe, held in (
        ("testing.oldest", slice(2)),
        ("testing.feed", slice(2)),
        ("testing.tail", slice(3, 6)),
    ):
        await space.open(recipe)
        ids = await _blocks(space, 6)
        there = ids[held]
        async with Window(space.port) as window:
            at = await shown(window, space.page, *there)
            last = await _add(window, at, after=there[-1])
            first = await _add(window, at, before=there[0])
            now = await until(
                lambda ids={first, last}, at=at: ids <= {*window.lists[at]} and window.lists[at]
            )
            assert [id for id in now if id in (*there, first, last)] == [first, *there, last]
            inside = await _inside(space)
            assert now == inside[inside.index(now[0]) :][: len(now)]


async def test_a_list_that_follows_begins_at_its_end_and_loads_up(space):
    await space.open("testing.tail")
    ids = await _blocks(space, 8, "pid")
    async with Window(space.port) as window, Window(space.port) as other:
        at, there = [await shown(each, space.page, *ids[-3:]) for each in (window, other)]
        ids.append(await space.block("pid"))
        await _shows(window, at, *ids[-4:])
        # Only those run, and those that do go on as more come.
        runs = [await until(lambda b=b: window.run_of(b, at)) for b in ids[-4:]]
        assert await space.run(Runs.by_cell(ids[0]).count()) == 0
        await window.says(at, "arrangement.near_edge", edge="end")
        # Two asks at once: each gets its own.
        await window.says(at, "arrangement.near_edge", edge="start")
        await window.says(at, "arrangement.near_edge", edge="start")
        await _shows(window, at, *ids[-8:])
        await until(lambda: all(window.run_of(b, at) for b in ids[-8:]))
        assert [window.run_of(b, at) for b in ids[-4:]] == runs
        # Each window has its own.
        assert other.lists[there] == ids[-4:]

        # What was loaded stays so, when the first of them goes, moves, or gets one above. As
        # many as were asked for are there as long as the Page has them.
        await space.run(Cell.from_id(ids[1]).detach())
        await _shows(window, at, ids[0], *ids[2:])
        await space.run(move(ids[0], space.page))
        await _shows(window, at, *ids[2:], ids[0])
        assert {op for op, _ in window.changes[2:]} <= {"insert", "remove"}
        assert [window.run_of(b, at) for b in ids[-4:]] == runs
        # There are no more. What comes above the first shows, as the end was reached.
        await window.says(at, "arrangement.near_edge", edge="start")
        await asyncio.sleep(QUIET)
        new = await space.block("pid")
        await space.run(move(new, space.page, ids[2]))
        await _shows(window, at, new, *ids[2:], ids[0])


async def test_a_list_with_the_newest_first_takes_in_what_comes_on_top(space):
    await space.open("testing.feed")
    ids = await _blocks(space, 6)
    async with Window(space.port) as window:
        at = await shown(window, space.page, *ids[:2])
        for _ in range(3):
            new = await space.block("yields")
            await space.run(move(new, space.page, ids[0]))
            ids.insert(0, new)
        await _shows(window, at, *ids[:5])
        await window.says(at, "arrangement.near_edge", edge="start")
        await window.says(at, "arrangement.near_edge", edge="end")
        await _shows(window, at, *ids[:7])
        # The last that is loaded goes, and the next one comes for it.
        await space.run(Cell.from_id(ids[6]).detach())
        await _shows(window, at, *ids[:6], ids[7])


async def test_without_a_window_only_what_it_begins_with_runs(space):
    await space.open("testing.tail")
    ids = await _blocks(space, 6)
    going = asyncio.create_task(space.run(run(space.page)))

    async def ran():
        some = [Runs.by_cell(id).first() for id in ids]
        began = [await space.run(nu.Fallback(one.started_at, None)) for one in some]
        return {id: when for id, when in zip(ids, began, strict=True) if when}

    while len(await ran()) < 3:
        assert not going.done()
        await asyncio.sleep(0.05)
    await asyncio.sleep(QUIET)
    began = await ran()
    # The last one first.
    assert sorted(began, key=began.get) == ids[-1:-4:-1]
    going.cancel()
    with suppress(asyncio.CancelledError):
        await going


async def test_a_block_goes_from_page_to_page_and_keeps_its_place_nowhere_else(space):
    layout, a, b = space.page, *await _blocks(space, 2)
    await space.open("nuspace.list")
    page, c, d = space.page, *await _blocks(space, 2)

    def alone(*ids):
        return [{"kind": "block", "block": id} for id in ids]

    def strip(*ids):
        return {"kind": "strip", "columns": [{"blocks": [id], "share": 0.5} for id in ids]}

    await space.shows(layout, page)
    async with Window(space.port) as window:
        rows, ids = await shown(window, layout, a, b), await shown(window, page, c, d)

        async def sits(*said):
            await until(lambda: window.tree[rows]["arrangement.rows"] == list(said), str(said))

        # Beside one of a Layout. It is never at the end before.
        said = {"rows": [strip(a, c), *alone(b)]}
        await window.says(rows, "arrangement.place", blocks=[c], at=said)
        await sits(strip(a, c), *alone(b))
        await _shows(window, ids, d)
        sent = [
            frame.payload["arrangement.rows"]
            for frame in window.frames
            if frame.op == "write" and frame.ref == rows and "arrangement.rows" in frame.payload
        ]
        assert sent == [alone(a, b), [strip(a, c), *alone(b)]]
        await until(lambda: window.run_of(c, rows) and not window.run_of(c, ids))

        # Into a List, above one, and it is loaded in its place at once.
        window.changes.clear()
        await window.says(ids, "arrangement.place", blocks=[a], at={"before": d})
        await _shows(window, ids, a, d)
        assert window.changes == [("insert", {"ids": [a], "after": ""})]
        await sits(*alone(c, b))
        # By the sidebar it comes last, wherever it was before.
        await space.run(move(a, layout))
        await sits(*alone(c, b, a))
        await _shows(window, ids, d)

        # One that somebody took out meanwhile, and a Page into its own Block: nothing happens.
        await space.run(Cell.from_id(b).detach())
        await sits(*alone(c, a))
        await window.says(ids, "arrangement.place", blocks=[b], at={"after": d})
        await window.says(rows, "arrangement.place", blocks=[b], at={"rows": alone(b, c, a)})
        await window.says(ids, "arrangement.place", blocks=[layout], at={})
        await window.says(ids, "arrangement.place", blocks=[page], at={})
        await window.says(rows, "arrangement.place", blocks=[d], at={"rows": "nope"})
        await window.says(rows, "arrangement.place", blocks=[d], at={"after": c})
        await sits(*alone(c, d, a))
        said = [c["error"] for c in window.commands if c["op"] == "refused"]
        assert len(said) == 4
        assert said.count(f"cell {b} is not in the space") == 2
        assert await space.run(Cell.from_id(b).parent().is_null())
        assert await _inside(space, page) == [layout]
        await drew(window, rows, d)
    assert await space.run(Cell.from_id(page).parent()) == ROOT


async def _began(space, ids):
    """These in the order they began."""
    when = [await space.run(Runs.by_cell(id).first().started_at) for id in ids]
    return [id for _, id in sorted(zip(when, ids, strict=True))]


@pytest.mark.parametrize(
    ("recipe", "first", "more", "edge"),
    [
        ("testing.tail", slice(5, 8), slice(3, 5), "start"),
        ("testing.feed", slice(2), slice(2, 4), "end"),
    ],
)
async def test_what_is_nearest_to_the_view_begins_first(space, recipe, first, more, edge):
    await space.open(recipe)
    ids = await _blocks(space, 8, "pid")

    async def began(window, at, some):
        for id in some:
            await until(lambda id=id: window.run_of(id, at))
        return await _began(space, some)

    way = -1 if edge == "start" else 1
    async with Window(space.port) as window:
        at = await shown(window, space.page, *ids[first])
        assert await began(window, at, ids[first]) == ids[first][::way]
        await window.says(at, "arrangement.near_edge", edge=edge)
        assert await began(window, at, ids[more]) == ids[more][::way]


@pytest.mark.parametrize("recipe", ["nuspace.list", "nuspace.page"])
async def test_a_new_name_or_place_runs_nothing_again(space, recipe):
    await space.open(recipe)
    ids = await _blocks(space, 3, "pid")
    async with Window(space.port) as window:
        at = await shown(window, space.page, *ids)
        runs = [await until(lambda id=id: window.run_of(id, at)) for id in ids]
        await space.run(Cell.from_id(ids[0]).set_name("other"))
        await space.run(move(ids[0], space.page))
        await asyncio.sleep(QUIET)
        assert [window.run_of(id, at) for id in ids] == runs
        # Many at once are each there once.
        more = await asyncio.gather(*(space.block("yields") for _ in range(20)))
        await until(lambda: all(window.run_of(id, at) for id in more))


async def test_a_page_hears_only_of_its_own_blocks(space):
    await space.open("testing.counting")
    a = await space.block("yields")
    count = state(Noted, space.page).count

    async def heard():
        return await space.run(kv.atomic(count.fallback(0)))

    (other,) = await space.run(nuspace.add("nuspace.page", ROOT))
    async with Window(space.port) as window:
        at = await shown(window, space.page, a)
        await asyncio.sleep(QUIET)
        before = await heard()
        for _ in range(5):
            await space.block("yields", parent=other)
        await asyncio.sleep(QUIET)
        assert await heard() == before
        # A child that becomes one, and is none any more.
        b = await space.block("yields", cls=())
        await space.run(Cell.from_id(b).add_class("block"))
        await _shows(window, at, a, b)
        await space.run(Cell.from_id(a).remove_class("block"))
        await _shows(window, at, b)
        assert await heard() > before


async def test_an_arrangement_of_ones_own_needs_only_to_show(space):
    await space.open("testing.inbox")
    a, b = await _blocks(space, 2)
    async with Window(space.port) as window:
        at = await shown(window, space.page, b, a)
        assert window.tree[at]["arrangement.enabled"] is True
        new = await _add(window, at)
        await _shows(window, at, new, b, a)
        await window.says(at, "membership.remove", blocks=[a, b])
        await _shows(window, at, new)
        await window.says(at, "membership.restore", blocks=[a, b], at={"before": new})
        await _shows(window, at, new, b, a)
        await window.says(at, "arrangement.place", blocks=[new], at={"before": a})
        await _shows(window, at, b, a, new)


async def test_what_a_part_says_first_may_fail_and_the_rest_is_there(space):
    await space.open("testing.gauge")
    a = await space.block("says", "args = {'text': 'a'}")
    async with Window(space.port) as window:
        at = await shown(window, space.page, a)
        await drew(window, at, a, said="a")
        said = [c["error"] for c in window.commands if c["op"] == "refused"]
        assert said == ["the gauge has no needle"]


@pytest.mark.parametrize("line", ["List", "Layout"])
async def test_what_goes_between_the_look_and_the_move_stays_gone(space, line):
    """Somebody takes the Cell out after it was looked at: the commit that moves it looks again."""
    await space.open("nuspace.list")
    a = await space.block("yields")
    (other,) = await space.run(nuspace.add("nuspace.page", ROOT))
    kind = getattr(arrangement, line)
    there = nu.Reject(Cell.from_id(a).path().is_null(), "gone", exc_cls=Refused)
    put = kind.put(nu.List.of(a), {}, there)
    # In the middle of it: between the rows and the move of a Layout, right before that of a List.
    taken = kv.atomic(Cell.from_id(a).detach())
    steps = list(nu.tree.children(put)) if line == "Layout" else [put]
    put = nu.Sequential(*steps[:-1], taken, steps[-1])
    with pytest.raises(Refused, match="gone"):
        await space.run(nu.let(Here, put, cell=other, run="r", path="/other"))
    assert await space.run(Cell.from_id(a).is_top())
