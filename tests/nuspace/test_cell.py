"""``Cell``: by path and by id, what it has, where it leads, and what none looks like."""

from __future__ import annotations

import threading

import pytest
from cell_model import Held, grow, none, seeded

import nu
import nustd.kv as kv
from nuspace.cell import Cell, add, attach, detach, edit, make, set_attribute
from nuspace.errors import Missing, NuspaceError, Refused
from nuspace.store import ROOT


BOTH = pytest.mark.parametrize("cells", ["memory", "sqlite"], indirect=True)


@pytest.fixture
def ids(cells):
    """The cells of ``WORLD`` by name::

    /
    ├── team
    │   ├── ideas
    │   └── helper
    └── status

    old             detached
    └── draft
    (loose)         detached, with no name
    """
    team = cells.made(add, ROOT, "team", cls=["board"])
    old = cells.made(add, ROOT, "old")
    ids = {
        "root": ROOT,
        "team": team,
        "ideas": cells.made(add, team, "ideas"),
        "helper": cells.made(
            add, team, "helper", cls=["web", "svc"], attributes={"n": 3}, spec="x.spec", version="1"
        ),
        "status": cells.made(add, ROOT, "status"),
        "old": old,
        "draft": cells.made(add, old, "draft"),
        "loose": cells.made(make),
    }
    cells.run_sync(detach(old))
    return ids


def looks(name, **what):
    """All that can be read of a cell. What is left out is empty."""
    empty = {"name": name, "cls": [], "attributes": {}, "path": None, "parent": None}
    content = {"spec": None, "version": None, "args": None}
    steps = {"children": [], "siblings": [], "ancestors": [], "descendants": []}
    return {"exists": True, **empty, **content, **steps, **what}


WORLD = {
    "root": looks(
        None,
        path="/",
        children=["team", "status"],
        descendants=["team", "ideas", "helper", "status"],
    ),
    "team": looks(
        "team",
        cls=["board"],
        path="/team",
        parent="root",
        children=["ideas", "helper"],
        siblings=["status"],
        ancestors=["root"],
        descendants=["ideas", "helper"],
    ),
    "ideas": looks(
        "ideas",
        path="/team/ideas",
        parent="team",
        siblings=["helper"],
        ancestors=["team", "root"],
    ),
    "helper": looks(
        "helper",
        cls=["web", "svc"],
        attributes={"n": 3},
        spec="x.spec",
        version="1",
        args="",
        path="/team/helper",
        parent="team",
        siblings=["ideas"],
        ancestors=["team", "root"],
    ),
    "old": looks("old", children=["draft"], descendants=["draft"]),
    "draft": looks("draft", parent="old", ancestors=["old"]),
    "loose": looks(None),
}

NOTHING = looks(None, exists=False, cls=None, attributes=None)


async def look(cells, cell, ids):
    """All that ``cell`` reads, with names for ids. See ``looks``."""
    names = {id: name for name, id in ids.items()}
    has = ("name", "cls", "attributes", "spec", "version", "args")
    seen = {what: none(await cells.run(getattr(cell, what))) for what in has}
    seen["exists"] = await cells.run(cell.exists())
    seen["path"] = none(await cells.run(cell.path()))
    seen["parent"] = names.get(none(await cells.run(cell.parent())))
    for step in ("children", "siblings", "ancestors", "descendants"):
        found = await cells.run(getattr(cell, step)().to_list())
        seen[step] = [names[id] for id in found]
    return seen


def test_look_covers_every_public_read():
    """A new property or method on ``Cell`` needs a place in this file."""
    public = {name for name in vars(Cell) if not name.startswith("_")}
    others = {"from_path", "from_id", "at", "id", "select", "matches"}
    watches = {"on_change", "on_entry_change", "on_children_change"}
    assert public == set(NOTHING) | others | watches


# --- reaching one ---


@BOTH
@pytest.mark.parametrize("name", WORLD)
async def test_what_a_cell_has_and_where_it_leads(cells, ids, name):
    cell = Cell.from_id(ids[name])
    assert await look(cells, cell, ids) == WORLD[name]
    assert await cells.run(cell) == await cells.run(cell.id) == ids[name]


@pytest.mark.parametrize("name", WORLD)
async def test_every_way_to_give_a_cell_reads_the_same(cells, ids, name):
    id, path = ids[name], WORLD[name]["path"]
    await cells.run(Held.id.set(id))
    ways = [Cell(id), Cell.from_id(nu.Str(id) + ""), Cell.from_id(Cell.from_id(id))]
    ways += [Cell.from_id(Held.id), Cell(Held.id), Cell.from_id(id).at(".")]
    if path:
        ways += [
            Cell.from_path(path),
            Cell.from_path(nu.Str(path) + ""),
            Cell.from_id("nope").at(path),
        ]
        ways += [Cell.from_path(Cell.from_id(id).path())]
    for cell in ways:
        assert await cells.run(cell) == id
        assert await look(cells, cell, ids) == WORLD[name]


async def test_an_id_given_to_cell_is_trusted_and_from_id_looks(cells):
    assert await cells.run(Cell("nope").exists())
    assert not await cells.run(Cell.from_id("nope").exists())
    with pytest.raises(Missing, match=r"^no cell nope$"):
        await cells.run(detach(Cell("nope")))


@BOTH
@pytest.mark.parametrize("id", ["", "a/b", "é", "Root", "__order__", "__meta__", "x" * 5000])
async def test_an_id_the_space_does_not_have_is_no_cell(cells, ids, id):
    assert await look(cells, Cell.from_id(id), ids) == NOTHING


@pytest.mark.parametrize(
    ("path", "name"),
    [
        ("/", "root"),
        ("/.", "root"),
        ("/team", "team"),
        ("/./team/.", "team"),
        ("/team/..", "root"),
        ("/team/ideas/../helper", "helper"),
        ("/..", None),
        ("/team/../..", None),
        ("/nope", None),
        ("/nope/..", None),
        ("/team/status", None),
        ("/ideas", None),
        ("/Team", None),
        ("/old", None),
    ],
)
async def test_a_path_leads_to_one_cell_or_none(cells, ids, path, name):
    assert none(await cells.run(Cell.from_path(path))) == ids.get(name)


@pytest.mark.parametrize(
    ("start", "path", "name"),
    [
        ("team", "ideas", "ideas"),
        ("ideas", ".", "ideas"),
        ("ideas", "..", "team"),
        ("ideas", "../helper", "helper"),
        ("ideas", "../../status", "status"),
        ("ideas", "../ideas/..", "team"),
        ("ideas", "../..", "root"),
        ("ideas", "../../..", None),
        ("ideas", "../../../team", None),
        ("ideas", "helper", None),
        ("ideas", "nope/..", None),
        ("ideas", "/status", "status"),
        ("ideas", "/", "root"),
        ("old", "draft", "draft"),
        ("draft", "..", "old"),
        ("draft", "../draft", "draft"),
        ("draft", "../..", None),
        ("draft", "/team", "team"),
        ("loose", ".", "loose"),
        ("loose", "..", None),
    ],
)
async def test_at_starts_from_the_cell_or_from_root(cells, ids, start, path, name):
    cell = Cell.from_id(ids[start])
    assert none(await cells.run(cell.at(path))) == ids.get(name)
    assert none(await cells.run(cell.at(nu.Str(path) + ""))) == ids.get(name)


async def test_at_goes_on_from_at(cells, ids):
    ideas = Cell.from_id(ids["ideas"])
    assert await cells.run(ideas.at("..").at("..").at("team/helper")) == ids["helper"]
    assert await cells.run(ideas.parent().parent().at("status").parent()) == ROOT


async def test_a_cell_is_found_by_any_name_a_slug_can_be(cells, ids):
    for name in ("__order__", "__meta__", "0", "-", "_", "None", "n" * 300):
        id = cells.made(add, ids["team"], name)
        assert await cells.run(Cell.from_path(f"/team/{name}")) == id
        assert await cells.run(Cell.from_id(id).path()) == f"/team/{name}"


# --- when it is looked up ---


async def test_a_path_follows_the_place_and_an_id_the_cell(cells, ids):
    by_path, by_id = Cell.from_path("/team/ideas"), Cell.from_id(ids["ideas"])
    for change, at_path, path in (
        (edit(ids["ideas"], name="plans"), None, "/team/plans"),
        (edit(ids["helper"], name="ideas"), "helper", "/team/plans"),
        (attach(ids["ideas"], ROOT), "helper", "/plans"),
        (detach(ids["ideas"]), "helper", None),
        (detach(ids["helper"]), None, None),
        (edit(ids["ideas"], name="ideas") >> attach(ids["ideas"], ids["team"]), "ideas", None),
    ):
        await cells.run(change)
        assert none(await cells.run(by_path)) == ids.get(at_path)
        assert await cells.run(by_id) == ids["ideas"]
        if path:
            assert await cells.run(by_id.path()) == path


async def test_a_term_is_read_when_the_cell_is_used(cells, ids):
    by_path, by_id = Cell.from_path(Held.text), Cell.from_id(Held.text)
    below, chosen = Cell(ROOT).at(Held.text), Cell(ROOT).select(Held.text).to_list()
    for name in ("team", "status"):
        await cells.run(Held.text.set(f"/{name}"))
        assert await cells.run(by_path.name) == name
        await cells.run(Held.text.set(name))
        assert await cells.run(below.name) == name
        assert await cells.run(chosen) == [ids[name]]
        await cells.run(Held.text.set(ids[name]))
        assert await cells.run(by_id.name) == name


TAKES_TEXT = {
    "from_path": lambda text: Cell.from_path(text),
    "at": lambda text: Cell(ROOT).at(text),
    "select": lambda text: Cell(ROOT).select(text).to_list(),
    "matches": lambda text: Cell(ROOT).matches(text),
}


@pytest.mark.parametrize(
    ("take", "text", "why"),
    [
        ("from_path", "team/ideas", "path 'team/ideas' has no start: use .at('team/ideas') on "),
        ("from_path", "..", "path '..' has no start: use .at('..') on the cell it starts from"),
        ("from_path", "/a//b", "path '/a//b', position 3: a step is missing"),
        ("from_path", "", "path '', position 0: a step is missing"),
        ("at", "a b", "path 'a b', position 1: "),
        ("select", ".a >", "selector '.a >', position 4: "),
        ("matches", "[name", "selector '[name', position 5: "),
    ],
)
async def test_bad_text_is_refused_at_build_and_a_bad_term_when_it_runs(cells, take, text, why):
    take = TAKES_TEXT[take]
    with pytest.raises(ValueError) as at_build:
        take(text)
    term = take(nu.Str(text) + "")
    with pytest.raises(ValueError) as when_run:
        await cells.run(term)
    assert str(when_run.value) == str(at_build.value)
    assert str(at_build.value).startswith(why)


@BOTH
async def test_reads_join_the_atomic_around_them(cells, ids):
    new, seen = Cell.from_path("/team/new"), Held.log
    change = add(ids["team"], "new") >> edit(new, cls=["x"]) >> set_attribute(new, "n", 1)
    read = seen.set(nu.List.of(new.exists(), new.path(), new.cls, new.attributes))
    await cells.run(kv.atomic(change >> read))
    assert await cells.run(seen) == [True, "/team/new", ["x"], {"n": 1}]
    with pytest.raises(Refused):
        await cells.run(kv.atomic(edit(new, name="gone") >> detach(ROOT)))
    assert await cells.run(new.exists())


@BOTH
def test_a_read_sees_one_state_of_the_space(cells):
    """While another thread renames a cell and its parent together, no path mixes the two."""
    top = cells.made(add, ROOT, "a")
    cell = Cell.from_id(cells.made(add, top, "a"))

    def rename_both():
        for name in "bababababababababababababababa":
            cells.run_sync(kv.atomic(edit(top, name=name) >> edit(cell, name=name)))

    writer, seen = threading.Thread(target=rename_both), set()
    writer.start()
    while writer.is_alive():
        seen.add(cells.run_sync(cell.path()))
        seen.add(cells.run_sync(Cell.from_path("/a/b").exists()))
    writer.join()
    assert seen <= {"/a/a", "/b/b", False}


# --- what it has ---


@BOTH
async def test_attributes_come_back_as_what_they_were(cells):
    given = {"s": "é ☃", "e": "", "i": 3, "big": 10**50, "f": 3.0, "t": True, "o": False}
    id = cells.made(add, ROOT, "a", attributes=given)
    read = await cells.run(Cell.from_id(id).attributes)
    assert {k: (type(v), v) for k, v in read.items()} == {k: (type(v), v) for k, v in given.items()}


async def test_what_it_has_can_be_worked_with_as_what_it_is(cells, ids):
    helper = Cell.from_id(ids["helper"])
    assert await cells.run(helper.name.upper() + "!") == "HELPER!"
    assert await cells.run(helper.cls.contains("web"))
    assert await cells.run(helper.attributes.get_item("n") + 1) == 4
    assert await cells.run(helper.path().split("/")) == ["", "team", "helper"]
    names = Cell(ROOT).children().map(lambda id: Cell(id).name).to_list()
    assert await cells.run(names) == ["team", "status"]


async def test_a_moved_cell_takes_its_new_place_in_tree_order(cells, ids):
    await cells.run(attach(ids["helper"], ids["team"], first=True) >> attach(ids["team"], ROOT))
    root = await look(cells, Cell(ROOT), ids)
    assert root["children"] == ["status", "team"]
    assert root["descendants"] == ["status", "team", "helper", "ideas"]


# --- none ---


NOWHERE = [
    (lambda ids: Cell.from_path("/nope"), "at /nope: no nope in root"),
    (lambda ids: Cell.from_path("/team/a/b"), "at /team/a/b: no a in {team}"),
    (lambda ids: Cell.from_path("/team/../.."), "at /team/../..: no .. in root"),
    (lambda ids: Cell(ROOT).parent(), "at ..: no .. in root"),
    (lambda ids: Cell(ids["old"]).parent(), "at ..: no .. in {old}"),
    (lambda ids: Cell(ids["old"]).at("draft/x"), "at draft/x: no x in {draft}"),
    (lambda ids: Cell.from_path("/status").at("../zip"), "at ../zip: no zip in root"),
    (lambda ids: Cell.from_id("nope"), "nope"),
    # the first place where it got lost
    (lambda ids: Cell.from_id("nope").at("x").parent(), "nope"),
    (lambda ids: Cell.from_path("/a/b").at("../c"), "at /a/b: no a in root"),
    (lambda ids: Cell.from_id(Cell.from_path("/nope")), "at /nope: no nope in root"),
    # a path or an id that reads NULL
    (lambda ids: Cell.from_path(Cell(ids["old"]).path()), "at the path <NULL {old}, which is de"),
    (lambda ids: Cell.from_path(Cell.from_id("nope").name), "at the path <NULL "),
    (lambda ids: Cell(ROOT).at(Cell(ids["loose"]).name), "at the path <NULL "),
    (lambda ids: Cell.from_id(Cell(ids["loose"]).name), ""),
]


@pytest.mark.parametrize(("cell", "where"), NOWHERE)
async def test_no_cell_reads_empty_and_a_change_says_where_it_looked(cells, ids, cell, where):
    cell = cell(ids)
    assert await look(cells, cell, ids) == NOTHING
    for read in (cell, cell.id, cell.at("team")):
        assert none(await cells.run(read)) is None
    assert await cells.run(cell.select("*").to_list()) == []
    assert await cells.run(cell.matches("*")) is False
    for change in (detach(cell), add(cell, "x"), attach(ids["ideas"], cell), edit(cell, cls=[])):
        with pytest.raises(Missing) as missing:
            await cells.run(change)
        assert str(missing.value).startswith("no cell " + where.format(**ids))


async def test_a_selector_that_reads_null_finds_nothing(cells, ids):
    for text in (Cell(ids["loose"]).name, Cell.from_id("nope").path()):
        assert await cells.run(Cell(ROOT).select(text).to_list()) == []
        assert await cells.run(Cell(ROOT).matches(text)) is False


async def test_a_fallback_stands_in_for_what_is_not_there(cells, ids):
    nope = Cell.from_path("/nope")
    assert await cells.run(nope.name.fallback("nobody")) == "nobody"
    assert await cells.run(nope.path().fallback("nowhere")) == "nowhere"
    assert await cells.run(nope.cls.fallback([])) == []
    assert await cells.run(nope.fallback(Cell.from_path("/team"))) == ids["team"]
    with pytest.raises(TypeError, match="nothing is stored here"):
        await cells.run(nope.cls.contains("web"))


# --- in ops ---


async def test_a_cell_goes_wherever_an_id_goes(cells, ids):
    root, team, status = map(Cell.from_path, ("/", "/team", "/status"))
    await cells.run(
        attach(team.at("ideas"), root, before=status)
        >> attach(Cell.from_id(ids["old"]), status)
        >> attach(status.at("old/draft"), team, after=team.at("helper"))
    )
    order = ["team", "helper", "draft", "ideas", "status", "old"]
    assert (await look(cells, root, ids))["descendants"] == order


async def test_an_op_names_the_sibling_that_is_missing(cells, ids):
    with pytest.raises(NuspaceError, match=r"^no cell at /zip: no zip in root$"):
        await cells.run(add(ROOT, "x", before=Cell.from_path("/zip")))
    assert not await cells.run(Cell.from_path("/x").exists())


# --- long, deep and random ---


async def test_a_path_may_be_long(cells, ids):
    around = "/ideas/.." * 5_000
    assert await cells.run(Cell.from_path("/team" + around)) == ids["team"]
    assert await cells.run(Cell(ids["ideas"]).at("." + "/." * 5_000)) == ids["ideas"]


async def test_a_tree_may_be_deeper_than_python_can_nest(cells):
    depth = 1_100
    down = nu.ForRangeDo(0, depth, lambda _: add(Held.id, "d", into=Held.id))
    await cells.run(kv.atomic(Held.id.set(ROOT) >> down))
    last = Cell.from_id(await cells.run(Held.id))
    path = "/d" * depth
    assert await cells.run(last.path()) == path
    assert await cells.run(Cell.from_path(path) == last)
    assert await cells.run(last.at("/".join([".."] * depth))) == ROOT
    assert await cells.run(last.ancestors().count()) == depth
    assert await cells.run(Cell(ROOT).descendants().count()) == depth
    assert await cells.run(Cell(ROOT).select("d d > d").count()) == depth - 2
    assert await cells.run(last.matches("d > d d"))


@pytest.mark.parametrize("seed", range(12))
def test_every_walk_on_a_random_tree_goes_where_the_spec_says(cells, seed):
    rng = seeded(seed)
    tree = grow(cells, rng, size=2 + 2 * seed)
    read = cells.run_sync
    for id in tree.nodes:
        cell, said = Cell.from_id(id), f"seed {seed}, #{id} in\n{tree}"
        name, cls, attributes = tree.nodes[id]
        assert (none(read(cell.name)), read(cell.cls), read(cell.attributes)) == (
            name,
            cls,
            attributes,
        ), said
        assert none(read(cell.path())) == tree.path(id), said
        assert none(read(cell.parent())) == tree.parent(id), said
        assert read(cell.children().to_list()) == tree.kids[id], said
        assert read(cell.siblings().to_list()) == tree.siblings(id), said
        assert read(cell.ancestors().to_list()) == tree.ancestors(id), said
        assert read(cell.descendants().to_list()) == tree.below(id), said
        for _ in range(8):
            steps = [rng.choice(("..", ".", "a", "b", "c")) for _ in range(rng.randrange(1, 5))]
            path = rng.choice(("", "", "/")) + "/".join(steps)
            assert none(read(cell.at(path))) == tree.follow(id, path), f"{path!r}, {said}"
