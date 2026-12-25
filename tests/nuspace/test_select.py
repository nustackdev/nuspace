"""``select`` and ``matches``: which cells a selector finds, going down and coming up.

And the streams of a ``Cell``: what they read, and what a loop over one sees when the space changes.
"""

from __future__ import annotations

import pytest
from cell_model import Held, grow, random_parts, seeded, smallest, spell

import nu
import nustd.kv as kv
from nuspace.cell import Cell, add, attach, detach, edit
from nuspace.errors import Refused
from nuspace.store import ROOT


#: A loop that sees its own changes would never end.
pytestmark = pytest.mark.timeout(60)

BOTH = pytest.mark.parametrize("cells", ["memory", "sqlite"], indirect=True)


@pytest.fixture
def tree(cells):
    """What the tests call the cells, by id. ``team`` is a board, ``inner`` a board inside it."""
    made = {ROOT: "/"}
    for parent, name, cls, attributes in (
        ("/", "team", ["board"], {}),
        ("team", "inner", ["board", "web"], {}),
        ("inner", "inner/chart", ["web"], {"count": 3, "done": True}),
        ("inner", "inner/status", [], {}),
        ("team", "team/helper", ["web", "service"], {"icon": "bot", "title": 'a "b"'}),
        ("/", "/status", ["web"], {"count": "3", "done": False, "price": 1.5}),
        ("/", "/draft", [], {}),
    ):
        ids = {name: id for id, name in made.items()}
        id = cells.made(add, ids[parent], name.split("/")[-1], cls=cls, attributes=attributes)
        made[id] = name
    return made


@pytest.fixture
def ids(tree):
    return {name: id for id, name in tree.items()}


async def found(cells, tree, selector, cell=ROOT):
    return [tree[id] for id in await cells.run(Cell(cell).select(selector).to_list())]


# --- what is found ---


SELECTORS = {
    "*": ["team", "inner", "inner/chart", "inner/status", "team/helper", "/status", "/draft"],
    "status": ["inner/status", "/status"],
    ".web": ["inner", "inner/chart", "team/helper", "/status"],
    ".web.service": ["team/helper"],
    ".board .web": ["inner", "inner/chart", "team/helper"],
    ".board > .web": ["inner", "inner/chart", "team/helper"],
    ".board > .board > .web": ["inner/chart"],
    ".board .board .web": ["inner/chart"],
    "team > .web": ["inner", "team/helper"],
    "team status": ["inner/status"],
    "team > status": [],
    "team > * > *": ["inner/chart", "inner/status"],
    "[count]": ["inner/chart", "/status"],
    "[count=3]": ["inner/chart", "/status"],
    "[done]": ["inner/chart", "/status"],
    "[done=true]": ["inner/chart"],
    "[done=false]": ["/status"],
    "[price=1.5]": ["/status"],
    "[title=bot]": [],
    r'[title="a \"b\""]': ["team/helper"],
    "status.web[count=3]": ["/status"],
    "[name=status]": ["inner/status", "/status"],
    "[class=web][name=helper]": ["team/helper"],
    "[class][name][id]": ["team", "inner", "inner/chart", "team/helper", "/status"],
    "Status": [],
    ".we": [],
    ".Web": [],
    "[icon=Bot]": [],
    "[Icon]": [],
    "#nope": [],
}


@BOTH
async def test_select_from_root_finds_what_matches_says(cells, tree):
    for selector, names in SELECTORS.items():
        assert await found(cells, tree, selector) == names, selector
        matching = {
            name for id, name in tree.items() if await cells.run(Cell(id).matches(selector))
        }
        assert matching - {"/"} == set(names), selector
        assert ("/" in matching) == (selector == "*")


async def test_a_selector_starts_below_its_cell(cells, tree, ids):
    team = ids["team"]
    assert await found(cells, tree, "> *") == ["team", "/status", "/draft"]
    assert await found(cells, tree, "> .web", team) == ["inner", "team/helper"]
    assert await found(cells, tree, "> .web > .web", team) == ["inner/chart"]
    assert await found(cells, tree, "* > *", team) == ["inner/chart", "inner/status"]
    assert await found(cells, tree, "team", team) == []


async def test_neither_the_cell_nor_what_is_above_it_is_a_part(cells, tree, ids):
    assert await found(cells, tree, ".board > .web", ids["team"]) == ["inner/chart"]
    assert await found(cells, tree, ".board .web", ids["inner"]) == []
    assert await found(cells, tree, f"#{ROOT} *") == []


async def test_a_star_is_any_cell_and_root_only_when_matching(cells, tree, ids):
    assert await found(cells, tree, "* *") == [
        "inner",
        "inner/chart",
        "inner/status",
        "team/helper",
    ]
    assert await found(cells, tree, "* > * > *") == ["inner/chart", "inner/status"]
    assert await found(cells, tree, "* * * *") == []
    assert await cells.run(Cell(ids["team"]).matches("* *"))
    assert await cells.run(Cell(ids["inner/chart"]).matches("* * * *"))
    assert not await cells.run(Cell(ids["inner/chart"]).matches("* * * * *"))


async def test_an_id_finds_its_cell_only_below_the_start(cells, tree, ids):
    inner = f"#{ids['inner']}"
    assert await found(cells, tree, inner) == ["inner"]
    assert await found(cells, tree, f"{inner} > status") == ["inner/status"]
    assert await found(cells, tree, inner, ids["inner"]) == []


async def test_matches_counts_every_ancestor_root_too(cells, tree):
    await cells.run(edit(ROOT, cls=["home"]))
    draft = Cell.from_path("/draft")
    assert await cells.run(draft.matches(".home > draft"))
    assert await cells.run(Cell(ROOT).matches(".home"))
    assert await found(cells, tree, ".home > draft") == []


async def test_nothing_matches_a_selector_that_needs_a_start(cells, tree):
    for id in tree:
        assert await cells.run(Cell(id).matches("> *")) is False
        assert await cells.run(Cell(id).matches("> * > *")) is False


async def test_a_detached_cell_is_found_from_its_own_top_only(cells, tree, ids):
    await cells.run(detach(ids["inner"]))
    assert await found(cells, tree, "status") == ["/status"]
    assert await found(cells, tree, ".web", ids["inner"]) == ["inner/chart"]
    chart = Cell(ids["inner/chart"])
    assert await cells.run(chart.matches("inner > chart"))
    assert not await cells.run(chart.matches("team chart"))


@pytest.mark.parametrize(
    ("value", "same", "others"),
    [
        ("3", "3", ["3.0", "03", " 3"]),
        (3, "3", ["3.0", "03", "true"]),
        (3.0, "3.0", ["3"]),
        (1, "1", ["true", "True"]),
        (0, "0", ["", "false"]),
        (-1, "-1", ["1"]),
        (1e22, "1e+22", ["1e22", "10000000000000000000000"]),
        (float("inf"), "inf", ["Infinity"]),
        (True, "true", ["True", "1"]),
        (False, "false", ["False", "0", ""]),
        ("true", "true", ["True"]),
        ("", "", [" ", "None"]),
        (" pad ", " pad ", ["pad"]),
        ('a "b" \\', 'a "b" \\', ['a "b"']),
        ("x] > .y", "x] > .y", ["x"]),
        ("é", "é", ["e\u0301", "e"]),
        ("a\nb", "a\nb", ["a b"]),
        (10**50, "1" + "0" * 50, ["1e+50"]),
    ],
)
async def test_a_value_is_compared_as_text(cells, value, same, others):
    cell = Cell(cells.made(add, ROOT, "a", attributes={"v": value}))

    async def is_found(selector):
        matching = await cells.run(cell.matches(selector))
        assert matching == (await cells.run(Cell(ROOT).select(selector).count()) == 1)
        return matching

    def quoted(text):
        return '[v="' + text.replace("\\", "\\\\").replace('"', '\\"') + '"]'

    assert await is_found("[v]")
    assert await is_found(quoted(same))
    for other in others:
        assert not await is_found(quoted(other)), other


async def test_a_number_too_long_to_write_equals_no_text(cells):
    huge = 10**5000
    await cells.run(edit(ROOT, attributes={"n": huge}) >> add(ROOT, "a", attributes={"n": huge}))
    for selector, finds in (("[n]", True), ("[n=1]", False), ("[n=None]", False)):
        assert await cells.run(Cell(ROOT).matches(selector)) == finds
        assert await cells.run(Cell(ROOT).select(selector).count()) == finds


async def test_a_name_or_class_that_is_not_there_is_not_had(cells):
    root = Cell(ROOT)
    assert await cells.run(root.matches("[id]"))
    assert not await cells.run(root.matches("[name]"))
    assert not await cells.run(root.matches("[class]"))
    await cells.run(edit(ROOT, name="home", cls=["a"]))
    assert await cells.run(root.matches("[name][class]"))


async def test_an_attribute_is_never_taken_for_what_every_cell_has(cells):
    taken = {"cls": "x", "Id": "x", "attributes": "x", "path": "x"}
    marked = cells.made(add, ROOT, "a", cls=["real"], attributes=taken)
    cells.made(add, ROOT, "b", cls=["real"])
    for name in taken:
        assert await cells.run(Cell(ROOT).select(f"[{name}]").to_list()) == [marked]
        assert await cells.run(Cell(ROOT).select(f"[{name}=real]").to_list()) == []


async def test_bad_text_is_refused_on_no_cell_too(cells):
    nowhere, bad = Cell.from_path("/nope"), nu.Str("a,") + "b"
    for read in (nowhere.matches(bad), nowhere.select(bad).to_list(), nowhere.at(bad)):
        with pytest.raises(ValueError, match="position 1"):
            await cells.run(read)


# --- against the spec, at random ---


def agree(cells, tree, parts, how):
    """Hold ``select`` and ``matches`` of one random selector against the spec, from every cell."""
    rng = seeded(0)

    def differs(parts):
        text = spell(rng, parts)
        for id in tree.nodes:
            cell = Cell(id)
            chosen = cells.run_sync(cell.select(text).to_list())
            if chosen != tree.select(id, parts):
                return f"select({text!r}) from #{id}: {chosen}, not {tree.select(id, parts)}"
            if cells.run_sync(cell.matches(text)) != tree.matches(id, parts):
                return f"matches({text!r}) on #{id}: not {tree.matches(id, parts)}"
        return None

    if differs(parts):
        parts = smallest(parts, differs)
        pytest.fail(f"{how}, {differs(parts)}, in\n{tree}")


@pytest.mark.parametrize("seed", range(20))
def test_a_random_selector_on_a_random_tree_finds_what_the_spec_says(cells, seed):
    rng = seeded(seed)
    tree = grow(cells, rng, size=1 + seed)
    for _ in range(12):
        agree(cells, tree, random_parts(rng, tuple(tree.nodes)), f"seed {seed}")


@pytest.mark.parametrize("cells", ["sqlite"], indirect=True)
@pytest.mark.parametrize("seed", range(100, 103))
def test_the_same_on_sqlite(cells, seed):
    rng = seeded(seed)
    tree = grow(cells, rng, size=10)
    for _ in range(12):
        agree(cells, tree, random_parts(rng, tuple(tree.nodes)), f"seed {seed}")


def test_many_ways_to_match_find_a_cell_once(cells):
    line = [ROOT]
    for _ in range(12):
        line.append(cells.made(add, line[-1], "a"))
    assert cells.run_sync(Cell(ROOT).select("a " * 6).to_list()) == line[6:]


# --- what is read ---


@pytest.fixture
def reads(cells, tree):
    """Run a term. Yields the cells it looked at, and those whose children it looked for."""

    async def reads(term):
        cells.keys.clear()
        await cells.run(term)
        return [[tree[id] for id in cells.read(what)] for what in ("nodes", "entries")]

    return reads


async def test_select_goes_no_deeper_than_a_match_can_be(reads):
    root = Cell(ROOT)
    looked, opened = await reads(root.select("> .web").to_list())
    assert (looked, opened) == (["team", "/status", "/draft"], ["/"])
    looked, opened = await reads(root.select("> team > .web").to_list())
    assert (looked, opened) == (
        ["team", "inner", "team/helper", "/status", "/draft"],
        ["/", "team"],
    )
    looked, opened = await reads(root.children().to_list())
    assert (looked, opened) == ([], ["/"])


async def test_select_stops_reading_when_it_is_no_longer_pulled(reads):
    root = Cell(ROOT)
    assert await reads(root.select(".web").first()) == [["team", "inner"], ["/", "team"]]
    assert await reads(root.descendants().first()) == [[], ["/"]]
    assert await reads(root.select("status").map(lambda _: True).any()) == [
        ["team", "inner", "inner/chart", "inner/status"],
        ["/", "team", "inner", "inner/chart"],
    ]


async def test_matches_reads_upwards_and_only_as_far_as_it_has_to(cells, tree, ids):
    line = ["inner/chart", "inner", "team", "/"]
    for selector, looked_at, climbed_from in (
        (".web", 1, 0),
        (".nope", 1, 0),
        ("team .nope", 1, 0),
        ("team > .web", 2, 1),
        (".board .web", 2, 1),
        ("team .web", 3, 2),
        (".nope .web", 4, 4),
    ):
        cells.keys.clear()
        await cells.run(Cell(ids["inner/chart"]).matches(selector))
        assert [tree[id] for id in cells.read("nodes")] == line[:looked_at], selector
        assert [tree[id] for id in cells.read("indexes", "parents")] == line[:climbed_from], (
            selector
        )
        assert cells.read("entries") == []


@pytest.mark.parametrize("cells", ["sqlite"], indirect=True)
async def test_children_are_read_one_by_one_as_they_are_pulled(cells):
    wide, root = Cell(cells.made(add, ROOT, "wide")), Cell(ROOT)
    many = nu.ForRangeDo(0, 300, lambda n: add(wide, nu.Str("n") + nu.str(n)))
    await cells.run(kv.atomic(many))
    for stream in (wide.children(), wide.select("[id]"), root.select("wide > *")):
        cells.scanned.clear()
        await cells.run(stream.first())
        assert 0 < len(cells.scanned) < 10


async def test_a_cell_is_looked_at_once_however_many_parts_it_may_be(cells):
    await cells.run(Held.id.set(ROOT))
    grow_down = add(Held.id, "a", cls=["a"], into=Held.id)
    await cells.run(kv.atomic(nu.ForRangeDo(0, 40, lambda _: grow_down)))
    cells.keys.clear()
    assert await cells.run(Cell(ROOT).select(".a " * 20).count()) == 21
    classes = [key[2] for key in cells.keys if key[-1] == "cls"]
    assert len(classes) == len(set(classes)) == 40


# --- a loop over a stream ---


STREAMS = {
    "children": (lambda ids: Cell(ids["team"]).children(), ["inner", "team/helper"]),
    "siblings": (lambda ids: Cell(ids["/draft"]).siblings(), ["team", "/status"]),
    "ancestors": (lambda ids: Cell(ids["inner/chart"]).ancestors(), ["inner", "team", "/"]),
    "descendants": (lambda ids: Cell(ids["team"]).descendants(), SELECTORS["*"][1:5]),
    "select": (lambda ids: Cell(ROOT).select(".web"), SELECTORS[".web"]),
}

CHANGES = {
    "detach each": lambda id: nu.IfDo(id != ROOT, detach(id)),
    "unmark each": lambda id: edit(id, cls=[], attributes={}),
    "add below each": lambda id: add(id, "new", cls=["web"], first=True),
    "move each to the end": lambda id: nu.IfDo(id != ROOT, attach(id, Cell(id).parent())),
}

LOG = Held.log


def named(stream):
    """The names of the cells of a stream."""
    return stream.map(lambda id: Cell(id).name).to_list()


@pytest.mark.parametrize(
    ("cells", "drive"), [("memory", nu.run), ("sqlite", nu.run_in_loop)], indirect=["cells"]
)
@pytest.mark.parametrize("stream", STREAMS)
@pytest.mark.parametrize("change", CHANGES)
def test_a_stream_goes_on_with_what_was_there(cells, drive, tree, ids, stream, change):
    stream, there = STREAMS[stream]
    loop = nu.ForEachDo(stream(ids), lambda id: LOG.append(id) >> CHANGES[change](id))
    drive(LOG.set([]) >> loop, cells.ctx)
    assert [tree[id] for id in cells.run_sync(LOG)] == there


@BOTH
def test_what_is_pulled_late_is_as_old_as_the_first(cells, tree, ids):
    stream = cells.run_sync(Cell(ROOT).select("*"))
    assert tree[next(stream)] == "team"
    cells.run_sync(detach(ids["inner"]) >> attach(ids["/draft"], ids["team"], first=True))
    assert [tree[id] for id in stream] == SELECTORS["*"][1:]
    assert cells.run_sync(named(Cell(ROOT).select("*"))) == ["team", "draft", "helper", "status"]


@BOTH
async def test_a_loop_reads_what_it_changed(cells, tree):
    """Only the stream is old. A read in the body is a new one."""
    again = nu.IfDo(Cell.from_path("/made").exists().not_(), add(ROOT, "made"))
    await cells.run(nu.ForEachDo(Cell(ROOT).descendants(), lambda _: again))
    assert await cells.run(named(Cell(ROOT).children())) == ["team", "status", "draft", "made"]


@BOTH
@pytest.mark.parametrize("change", ["detach each", "add below each", "move each to the end"])
async def test_in_an_atomic_a_list_is_taken_first_and_changed_after(cells, tree, change):
    webs = Cell(ROOT).select(".web").to_list()
    loop = nu.ForEachDo(webs, lambda id: LOG.append(id) >> CHANGES[change](id))
    await cells.run(LOG.set([]) >> kv.atomic(loop))
    assert [tree[id] for id in await cells.run(LOG)] == SELECTORS[".web"]


@BOTH
async def test_in_an_atomic_a_stream_reads_what_was_written_before_it(cells, tree, ids):
    change = detach(ids["inner"]) >> add(ids["team"], "new", cls=["web"], first=True)
    await cells.run(kv.atomic(change >> LOG.set(named(Cell(ids["team"]).select(".web")))))
    assert await cells.run(LOG) == ["new", "helper"]


@BOTH
async def test_a_refused_change_ends_the_loop_and_undoes_only_its_own_atomic(cells, tree):
    root = Cell(ROOT)
    loop = nu.ForEachDo(
        root.children().to_list(),
        lambda id: nu.Reject(Cell(id).name == "status", "no", exc_cls=Refused) >> detach(id),
    )
    with pytest.raises(Refused):
        await cells.run(kv.atomic(loop))
    assert await cells.run(named(root.children())) == ["team", "status", "draft"]
    with pytest.raises(Refused):
        await cells.run(loop)
    assert await cells.run(named(root.children())) == ["status", "draft"]


@BOTH
def test_a_stream_dropped_halfway_leaves_the_space_free(cells, tree, ids):
    for n in range(20):
        stream = cells.run_sync(Cell(ROOT).select("*"))
        assert tree[next(stream)] == "team"
        if n % 2:
            stream.close()
        assert cells.run_sync(Cell(ROOT).select("*").first()) == ids["team"]
        cells.run_sync(add(ids["/draft"], f"n{n}"))
    assert cells.run_sync(Cell(ids["/draft"]).children().count()) == 20


@BOTH
async def test_loops_over_streams_nest(cells, tree):
    root = Cell(ROOT)
    inside = nu.ForEachDo(
        root.children(),
        lambda id: nu.ForEachDo(Cell(id).children(), lambda kid: LOG.append(kid) >> detach(kid)),
    )
    await cells.run(LOG.set([]) >> inside)
    assert [tree[id] for id in await cells.run(LOG)] == ["inner", "team/helper"]
    assert await cells.run(named(root.descendants())) == ["team", "status", "draft"]
