"""``nuspace.cell``: each op's writes on cells, the stamps it moves, its raises, the reads, links."""

from __future__ import annotations

import re

import pytest
from _support import fixed
from _support.made import MADE

import nu
import nuspace
from nu.meta.construct import MConstruct
from nu.meta.validate import MValidate
from nuspace.errors import Exists, Missing, Refused, Removed
from nuspace.kernel.body import load
from nuspace.ops.run import chain_term
from nuspace.shapes import ROOT, Space
from nuspace.utils.fabrics import GetFabricsList
from nuspace.utils.tree import chain_of, path_of


STORES = ("memory", "sqlite")

nodes = Space.nodes
names = Space.indexes.by_name

#: A prog that draws: its built term holds a ui ref. Built with the cell's id offered.
UI_SRC = "import nustd.ui\n\n\ndef out(cell):\n    return nustd.ui.StatRef(cell).set_label('n')\n"

#: A prog that builds and draws, and breaks a core law: a query where a command goes.
INVALID_SRC = (
    "import nu, nustd.ui\n\n\n"
    "def out(cell):\n"
    "    return nu.Sequential(nustd.ui.StatRef(cell).set_label('n'), nu.Int(1) + 2, nu.Int(3))\n"
)


def cell(plane, id, **kw):
    """``nuspace.cell.add`` with a prog that builds nothing, named after its id unless told otherwise."""
    kw.setdefault("name", id)
    return fixed.cell(plane, "s", id=id, **kw)


async def do(store, term):
    return await store.run(nuspace.atomic(term))


async def listed(store, p="p"):
    return await store.read(nuspace.plane.children(p))


async def listed_at(store, p="p"):
    """Plane ``p``'s ``Children.modified_at``: the stamp of its entries."""
    return await store.read(Space.entries[p].modified_at)


@pytest.fixture
async def plane(store):
    await do(
        store,
        fixed.plane(ROOT, "s", id="p", name="p") >> fixed.plane(ROOT, "s", id="q", name="q"),
    )
    return store


async def test_add_writes_the_node_its_entry_and_counts_on_the_plane(plane):
    store = plane
    c = await store.made(
        nuspace.atomic(
            nuspace.cell.add(
                "p",
                "def out():\n    return nu.Noop()\n",
                name="Note",
                classes=["prose"],
                meta={"a": 1},
                id_into=MADE,
            )
        )
    )
    assert re.fullmatch(r"[a-z]+-[a-z]+-[1-9A-HJ-NP-Za-km-z]{6}", c), c
    row = await store.read(nodes[c].extract())
    assert {
        k: row[k] for k in ("kind", "prog_version", "version", "classes", "spec", "meta", "fabrics")
    } == {
        "kind": "cell",
        "prog_version": 1,
        "version": 0,
        "classes": ["prose"],
        "spec": "",
        "meta": {"a": 1},
        "fabrics": [],
    }
    assert row["system"] is False
    assert await listed(store) == [c]
    assert await store.read(names["p"].ids["Note"]) == c
    assert await store.read(nu.list(Space.indexes.by_node[c].ids.keys())) == ["p"]
    assert await listed_at(store) >= row["created_at"]
    assert await store.read(path_of(chain_of(c))) == "/p/Note"


async def test_add_works_out_the_fabrics_from_the_prog(plane):
    store = plane
    await do(store, fixed.cell("p", UI_SRC, id="u", name="u"))
    await do(store, fixed.cell("p", "not python (", id="bad", name="bad"))
    assert await store.read(nodes["u"].fabrics) == ["ui"]
    assert await store.read(nodes["bad"].fabrics) == []


async def test_add_and_set_prog_store_fabrics_worked_out_already(plane):
    store = plane
    # Given fabrics are stored as they are; the prog is built only to validate it.
    await do(store, cell("p", "a", fabrics=["ui"]))
    assert await store.read(nodes["a"].fabrics) == ["ui"]
    found = GetFabricsList(nu.MSource(UI_SRC).construct(scope={"plane": "p", "cell": "b"}))
    await do(store, fixed.cell("p", UI_SRC, id="b", name="b", fabrics=found))
    assert await store.read(nodes["b"].fabrics) == ["ui"]
    await do(store, nuspace.cell.set_prog("b", UI_SRC, fabrics=[]))
    row = await store.read(nodes["b"].extract())
    assert (row["prog"], row["fabrics"], row["prog_version"]) == (UI_SRC, [], 2)
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("b")))
    with pytest.raises(Removed):
        await do(store, nuspace.cell.set_prog("b", "s", fabrics=[]))


async def test_a_prog_that_does_not_build_or_validate_still_saves(plane):
    store = plane
    await do(store, fixed.cell("p", "not python (", id="a", name="a"))
    await do(store, fixed.cell("p", INVALID_SRC, id="b", name="b"))
    # Stored as written, no fabric: the draw in ``b`` is not counted, it does not validate.
    for c, src in (("a", "not python ("), ("b", INVALID_SRC)):
        row = await store.read(nodes[c].extract())
        assert (row["prog"], row["fabrics"], row["prog_version"]) == (src, [], 1)
    # The tab saves on every keystroke: a set_prog that breaks it lands all the same.
    await do(store, fixed.cell("p", UI_SRC, id="c", name="c"))
    await do(store, nuspace.cell.set_prog("c", INVALID_SRC))
    row = await store.read(nodes["c"].extract())
    assert (row["prog"], row["fabrics"], row["prog_version"]) == (INVALID_SRC, [], 2)
    await do(store, nuspace.cell.set_prog("c", "not python ("))
    assert await store.read(nodes["c"].prog_version) == 3


@pytest.fixture
def counted(monkeypatch):
    """How many builds and validations ran, by counting ``MConstruct`` and ``MValidate``."""
    seen = {"built": 0, "validated": 0}
    term, judge = MConstruct._term, MValidate._judge

    def built(result):
        seen["built"] += 1
        return term(result)

    def validated(program, laws):
        seen["validated"] += 1
        return judge(program, laws)

    monkeypatch.setattr(MConstruct, "_term", staticmethod(built))
    monkeypatch.setattr(MValidate, "_judge", staticmethod(validated))
    return seen


async def test_a_write_builds_once_and_validates_unless_skipped(plane, counted):
    store = plane

    async def costs(term):
        before = dict(counted)
        await do(store, term)
        return counted["built"] - before["built"], counted["validated"] - before["validated"]

    # One build serves the fabrics and the check.
    assert await costs(fixed.cell("p", UI_SRC, id="a", name="a")) == (1, 1)
    assert await costs(nuspace.cell.set_prog("a", UI_SRC)) == (1, 1)
    # Fabrics given: still built, to validate.
    assert await costs(fixed.cell("p", UI_SRC, id="b", name="b", fabrics=["ui"])) == (1, 1)
    # Skipped: built for its fabrics only.
    assert await costs(fixed.cell("p", UI_SRC, id="c", name="c", skip_validation=True)) == (1, 0)
    assert await store.read(nodes["c"].fabrics) == ["ui"]
    assert await costs(nuspace.cell.set_prog("c", UI_SRC, skip_validation=True)) == (1, 0)
    # Skipped with fabrics given: nothing built at all, the fabrics stored as given.
    skipped = nuspace.cell.add("p", INVALID_SRC, name="d", fabrics=["ui"], skip_validation=True)
    assert await costs(skipped) == (0, 0)
    assert await costs(nuspace.cell.set_prog("c", "x", fabrics=[], skip_validation=True)) == (0, 0)
    plane_add = nuspace.plane.add("p", "s", name="e", skip_validation=True)
    assert await costs(plane_add) == (1, 0)
    # A term, read when the write runs.
    termed = nuspace.cell.add("p", UI_SRC, name="f", fabrics=[], skip_validation=nu.Literal(True))
    assert await costs(termed) == (0, 0)
    termed = nuspace.cell.add("p", UI_SRC, name="g", fabrics=[], skip_validation=nu.Literal(False))
    assert await costs(termed) == (1, 1)


async def test_a_run_drives_the_prog_with_no_law_check(plane, counted):
    store = plane
    ok = "import nu\n\n\ndef out(cell):\n    return nu.Str(cell) + '!'\n"
    await do(store, fixed.cell("p", ok, id="ok", name="ok"))
    # Stored past the check: it breaks a law, and a run still drives it.
    broken = "import nu\n\nout = nu.Sequential(nu.Int(1) + 2, nu.Int(3))\n"
    await do(store, fixed.cell("p", broken, id="bad", name="bad", skip_validation=True))
    before = counted["validated"]
    assert await store.run(load([ROOT, "p", "ok"]).compile().eval()) == "ok!"
    await store.run(load([ROOT, "p", "bad"]).compile().eval())
    assert counted["validated"] == before


async def test_names_keep_case_and_are_unique_per_plane_only(plane):
    store = plane
    await do(store, cell("p", "a", name="Total") >> cell("p", "b", name=nu.Str("total")))
    assert await store.read(names["p"].ids.extract()) == {"Total": "a", "total": "b"}
    with pytest.raises(Exists, match="Total"):
        await do(store, cell("p", "c", name="Total"))
    # The same name in another plane.
    await do(store, cell("q", "c", name="Total"))
    await do(store, nuspace.cell.rename(nuspace.Cell.from_id("a"), "Sum_2"))
    assert await store.read(names["p"].ids.extract()) == {"Sum_2": "a", "total": "b"}
    with pytest.raises(Refused, match="names"):
        await do(store, nuspace.cell.rename(nuspace.Cell.from_id("a"), "sum/2"))


async def test_add_places_and_raises(plane):
    store = plane
    await do(store, cell("p", "a") >> cell("p", "c"))
    await do(store, cell("p", "b", before="c") >> cell("q", "z"))
    assert await listed(store) == ["a", "b", "c"]
    with pytest.raises(Exists, match="cell a exists"):
        await do(store, cell("p", "a", name="other"))
    with pytest.raises(Missing, match="no plane nope"):
        await do(store, nuspace.cell.add("nope", "s"))
    with pytest.raises(Refused, match="not on plane p"):
        await do(store, nuspace.cell.add("p", "s", after="z"))
    with pytest.raises(Exists, match="name a is taken in plane p"):
        await do(store, cell("q", "k", name="a") >> cell("p", "k2", name="a"))
    with pytest.raises(Refused, match="names"):
        await do(store, nuspace.cell.add("p", "s", name="no/slash"))
    with pytest.raises(Refused, match="names"):
        await do(store, nuspace.cell.add("p", "s", name=nu.Str("@x")))
    with pytest.raises(Refused, match="cell a is not a plane"):
        await do(store, nuspace.cell.add("a", "s"))
    with pytest.raises(TypeError, match="prog"):
        nuspace.cell.add("p")
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("q")))
    with pytest.raises(Removed):
        await do(store, nuspace.cell.add("q", "s"))


async def test_add_with_no_name_generates_one_free_in_the_plane(plane):
    store = plane
    c = await store.made(nuspace.atomic(nuspace.cell.add("p", "s", id_into=MADE)))
    name = await store.read(Space.entries["p"].children[c].name)
    assert len(name.split("-")) == 3
    assert await store.read(names["p"].ids[name]) == c


async def test_remove_is_soft_and_frees_the_name(plane):
    store = plane
    await do(store, cell("p", "a", name="ka"))
    await unstamped(store, "a", "p")
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("a")))
    assert await listed(store) == []
    assert await store.read(Space.entries["p"].children["a"].name) == "ka"
    assert await store.read(Space.entries["p"].children["a"].removed_at.exists()) is True
    assert await store.read(names["p"].ids.extract()) == {}
    assert await store.read(nu.list(Space.removed.keys())) == ["p/a"]
    assert await store.read(nodes.contains("a")) is True
    assert await stamped(store, "a", "p") == [False, False]
    assert await relisted(store, "p") == [True]
    with pytest.raises(Removed):
        await do(store, nuspace.cell.remove(nuspace.Cell.from_id("a")))
    with pytest.raises(Missing):
        await do(store, nuspace.cell.remove(nuspace.Cell.from_id("nope")))


async def test_rename_moves_the_name_index_and_refuses_a_name_another_cell_holds(plane):
    store = plane
    await do(store, cell("p", "a", name="first") >> cell("p", "b", name="taken"))
    await do(store, nuspace.cell.rename(nuspace.Cell.from_id("a"), "second"))
    assert await store.read(names["p"].ids.extract()) == {"second": "a", "taken": "b"}
    assert await store.read(nuspace.cell.title(nuspace.Cell.from_id("a"))) == "second"
    # Renaming to the name it holds already changes nothing.
    await do(store, nuspace.cell.rename(nuspace.Cell.from_id("a"), "second"))
    assert await store.read(names["p"].ids.extract()) == {"second": "a", "taken": "b"}
    with pytest.raises(Exists, match="taken"):
        await do(store, nuspace.cell.rename(nuspace.Cell.from_id("a"), "taken"))
    assert await store.read(names["p"].ids.extract()) == {"second": "a", "taken": "b"}
    with pytest.raises(Refused, match="names"):
        await do(store, nuspace.cell.rename(nuspace.Cell.from_id("a"), ""))


async def unstamped(store, *ids):
    """Zero each node's ``modified_at`` and a plane's ``Children.modified_at``, so a test sees which ones an op stamps."""
    zero = [nodes[i].modified_at.set(0.0) for i in ids]
    zero += [nu.IfDo(Space.entries.contains(i), Space.entries[i].modified_at.set(0.0)) for i in ids]
    await do(store, nu.Sequential(*zero))


async def stamped(store, *ids):
    """Whether each node's own ``modified_at`` moved since :func:`unstamped`."""
    return [await store.read(nodes[i].modified_at) > 0 for i in ids]


async def relisted(store, *ids):
    """Whether each plane's ``Children.modified_at`` moved since :func:`unstamped`."""
    return [await store.read(Space.entries[i].modified_at) > 0 for i in ids]


async def test_move_reorders_within_the_plane(plane):
    store = plane
    await do(store, cell("p", "a") >> cell("p", "b") >> cell("p", "c"))
    await do(store, nuspace.cell.move(nuspace.Cell.from_id("c"), before="a"))
    assert await listed(store) == ["c", "a", "b"]
    await do(store, nuspace.cell.move(nuspace.Cell.from_id("c")))
    assert await listed(store) == ["a", "b", "c"]
    await do(store, nuspace.cell.move(nuspace.Cell.from_id("a"), after="b"))
    assert await listed(store) == ["b", "a", "c"]
    assert await store.read(nu.list(Space.indexes.by_node["a"].ids.keys())) == ["p"]


async def test_move_stamps_the_planes_children_and_no_node(plane):
    store = plane
    await do(store, cell("p", "a") >> cell("p", "b"))
    await unstamped(store, "a", "p", "q")
    await do(store, nuspace.cell.move(nuspace.Cell.from_id("a"), after="b"))
    assert await stamped(store, "a", "p", "q") == [False, False, False]
    assert await relisted(store, "p", "q") == [True, False]
    assert await store.read(nodes["a"].prog_version) == 1


async def test_move_is_allowed_on_a_system_plane(plane):
    store = plane
    await do(
        store,
        fixed.plane(ROOT, "s", id="sys", name="sys", system=True)
        >> cell("sys", "a")
        >> cell("sys", "b"),
    )
    await do(store, nuspace.cell.move(nuspace.Cell.from_id("b"), before="a"))
    assert await listed(store, "sys") == ["b", "a"]


async def test_move_raises(plane):
    store = plane
    await do(store, cell("p", "a") >> cell("q", "x"))
    with pytest.raises(Refused, match="not on plane p"):
        await do(store, nuspace.cell.move(nuspace.Cell.from_id("a"), before="x"))
    with pytest.raises(Refused, match="itself"):
        await do(store, nuspace.cell.move(nuspace.Cell.from_id("a"), after="a"))
    with pytest.raises(Refused, match="itself"):
        await do(store, nuspace.cell.move(nuspace.Cell.from_id("a"), after=nu.Str("a")))
    with pytest.raises(Missing):
        await do(store, nuspace.cell.move(nuspace.Cell.from_id("nope")))
    with pytest.raises(Missing):
        await do(store, nuspace.cell.move(nuspace.Cell.from_id("a"), before="nope"))
    await do(store, cell("p", "b") >> nuspace.cell.remove(nuspace.Cell.from_id("b")))
    with pytest.raises(Removed):
        await do(store, nuspace.cell.move(nuspace.Cell.from_id("b")))
    with pytest.raises(Removed):
        await do(store, nuspace.cell.move(nuspace.Cell.from_id("a"), before="b"))
    with pytest.raises(TypeError):
        nuspace.cell.move(nuspace.Cell.from_id("a"), before="x", after="x")
    assert await listed(store) == ["a"]


async def test_transfer_takes_a_cell_to_another_plane_in_one_commit(plane):
    store = plane
    await do(store, cell("p", "a") >> cell("p", "b") >> cell("q", "x") >> cell("q", "y"))
    await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("a"), "q", before="y"))
    assert await listed(store) == ["b"]
    assert await listed(store, "q") == ["x", "a", "y"]
    assert await store.read(nu.list(Space.indexes.by_node["a"].ids.keys())) == ["q"]
    assert await store.read(names["p"].ids.extract()) == {"b": "b"}
    assert await store.read(names["q"].ids["a"]) == "a"
    await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("b"), "q", name="bee"))
    assert await listed(store) == []
    assert await listed(store, "q") == ["x", "a", "y", "b"]
    assert await store.read(path_of(chain_of("b"))) == "/q/bee"


async def test_transfer_stamps_both_planes_children_and_no_node(plane):
    store = plane
    await do(
        store,
        fixed.plane(ROOT, "s", id="r", name="r")
        >> fixed.cell("p", UI_SRC, id="a", name="ka", classes=["prose"]),
    )
    before = await store.read(nodes["a"].extract())
    await unstamped(store, "a", "p", "q", "r")
    await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("a"), "q"))
    assert await stamped(store, "a", "p", "q", "r") == [False, False, False, False]
    assert await relisted(store, "p", "q", "r") == [True, True, False]
    after = await store.read(nodes["a"].extract())
    for k in ("prog_version", "fabrics", "spec", "prog", "classes"):
        assert after[k] == before[k], k
    assert await store.read(nuspace.cell.title(nuspace.Cell.from_id("a"))) == "ka"


async def test_transfer_raises(plane):
    store = plane
    await do(
        store,
        fixed.plane(ROOT, "s", id="sys", name="sys", system=True)
        >> cell("p", "a")
        >> cell("p", "b")
        >> cell("q", "x")
        >> cell("q", "n", name="a")
        >> cell("sys", "z"),
    )
    with pytest.raises(Refused, match="on plane p already"):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("a"), "p"))
    with pytest.raises(Refused, match="plane sys is a system plane"):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("b"), "sys"))
    with pytest.raises(Refused, match="plane root is a system plane"):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("b"), ROOT))
    with pytest.raises(Refused, match="plane sys is a system plane"):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("z"), "q"))
    with pytest.raises(Refused, match="not on plane q"):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("b"), "q", before="a"))
    with pytest.raises(Refused, match="itself"):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("a"), "q", after="a"))
    with pytest.raises(Missing):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("a"), "nope"))
    with pytest.raises(Missing):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("nope"), "q"))
    with pytest.raises(Missing):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("b"), "q", before="nope"))
    # A name taken in the target: refused, no suffix.
    with pytest.raises(Exists, match="name a is taken in plane q"):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("a"), "q"))
    with pytest.raises(Refused, match="cell x is not a plane"):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("a"), "x"))
    await do(
        store,
        fixed.plane(ROOT, "s", id="r", name="r") >> nuspace.cell.remove(nuspace.Cell.from_id("r")),
    )
    with pytest.raises(Removed):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("a"), "r"))
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("b")))
    with pytest.raises(Removed):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("b"), "q"))
    with pytest.raises(TypeError):
        nuspace.cell.transfer(nuspace.Cell.from_id("a"), "q", before="x", after="x")
    assert await listed(store) == ["a"]
    assert await listed(store, "q") == ["x", "n"]
    assert await listed(store, "sys") == ["z"]


async def test_edits_stamp_the_cell_alone_and_set_prog_moves_prog_version(plane):
    store = plane
    await do(store, cell("p", "a"))
    await unstamped(store, "a", "p")
    await do(store, nuspace.cell.rename(nuspace.Cell.from_id("a"), "A"))
    # The name is the entry's: the plane's children stamped, the node not.
    assert (await stamped(store, "a", "p"), await relisted(store, "p")) == ([False, False], [True])
    for edit in (
        nuspace.cell.set_meta("a", {"m": 1}),
        nuspace.cell.set_classes("a", ["prose"]),
        nuspace.cell.set_icon("a", "lucide:star"),
    ):
        await unstamped(store, "a", "p")
        await do(store, edit)
        assert (await stamped(store, "a", "p"), await relisted(store, "p")) == (
            [True, False],
            [False],
        )
    assert await store.read(nodes["a"].prog_version) == 1
    await unstamped(store, "a", "p")
    await do(store, nuspace.cell.set_prog("a", UI_SRC))
    assert (await stamped(store, "a", "p"), await relisted(store, "p")) == ([True, False], [False])
    row = await store.read(nodes["a"].extract())
    assert (row["prog"], row["fabrics"], row["prog_version"]) == (UI_SRC, ["ui"], 2)
    assert (row["classes"], row["icon"], row["meta"]) == (["prose"], "lucide:star", {"m": 1})
    assert await store.read(nuspace.cell.title(nuspace.Cell.from_id("a"))) == "A"
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("a")))
    for op in (
        nuspace.cell.rename(nuspace.Cell.from_id("a"), "x"),
        nuspace.cell.set_prog("a", "s"),
        nuspace.cell.set_meta("a", {}),
        nuspace.cell.set_classes("a", []),
        nuspace.cell.set_icon("a", ""),
    ):
        with pytest.raises(Removed):
            await do(store, op)


async def test_set_icon_takes_the_three_schemes_and_refuses_others(plane):
    store = plane
    await do(store, cell("p", "a"))
    for icon in ("lucide:star", "emoji:🌱", "gricon:k3Xa9P", ""):
        await do(store, nuspace.cell.set_icon("a", icon))
    for icon in ("star", "gricon:", "mdi:home"):
        with pytest.raises(Refused, match="gricon:<seed>"):
            await do(store, nuspace.cell.set_icon("a", icon))


async def test_exists_and_title(plane):
    store = plane
    await do(store, cell("p", "a") >> cell("p", "b", name="Bee"))
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("b")))
    assert await store.read(
        nu.List.of(
            nuspace.cell.exists(nuspace.Cell.from_id("a")),
            nuspace.cell.exists(nuspace.Cell.from_id("b")),
            nuspace.cell.exists(nuspace.Cell.from_id("b"), removed=True),
        )
    ) == [True, False, True]
    # A removed cell keeps its name.
    assert await store.read(
        nu.List.of(
            nuspace.cell.title(nuspace.Cell.from_id("a")),
            nuspace.cell.title(nuspace.Cell.from_id("b")),
        )
    ) == [
        "a",
        "Bee",
    ]
    with pytest.raises(Missing):
        await store.read(nuspace.cell.title(nuspace.Cell.from_id("nope")))


async def test_add_and_remove_stamp_the_planes_children_and_no_node(plane):
    store = plane
    await unstamped(store, "p", "q")
    await do(store, cell("p", "a"))
    assert await stamped(store, "p", "q") == [False, False]
    assert await relisted(store, "p", "q") == [True, False]
    await unstamped(store, "p", "q", "a")
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("a")))
    assert await stamped(store, "p", "q", "a") == [False, False, False]
    assert await relisted(store, "p", "q") == [True, False]


async def test_restore_takes_back_the_remove_where_it_was(plane):
    store = plane
    await do(store, cell("p", "a", name="ka") >> cell("p", "b") >> cell("p", "c"))
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("a")))
    await unstamped(store, "a", "p")
    born = await store.read(nodes["a"].prog_version)
    await do(store, nuspace.cell.restore(nuspace.Cell.from_id("a")))
    assert await listed(store) == ["a", "b", "c"]
    assert await store.read(Space.entries["p"].children["a"].removed_at.exists()) is False
    assert await store.read(names["p"].ids["ka"]) == "a"
    assert await store.read(nu.list(Space.removed.keys())) == []
    assert await store.read(nuspace.cell.exists(nuspace.Cell.from_id("a"))) is True
    # The node is not written: its prog version stays, the plane's run sees it back by membership.
    assert await store.read(nodes["a"].prog_version) == born
    assert await stamped(store, "a", "p") == [False, False]
    assert await relisted(store, "p") == [True]


async def test_restore_refuses_what_is_not_removed_by_itself(plane):
    store = plane
    await do(store, cell("p", "a") >> cell("q", "b"))
    with pytest.raises(Missing):
        await do(store, nuspace.cell.restore(nuspace.Cell.from_id("nope")))
    with pytest.raises(Refused, match="not removed"):
        await do(store, nuspace.cell.restore(nuspace.Cell.from_id("a")))
    # Went with its plane: the plane is what comes back.
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("q")))
    with pytest.raises(Refused, match="went with q"):
        await do(store, nuspace.cell.restore(nuspace.Cell.from_id("b")))


async def test_restore_refuses_a_removed_plane_or_a_taken_name(plane):
    store = plane
    await do(store, cell("p", "a", name="k") >> cell("q", "b"))
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("a")))
    await do(store, cell("p", "other", name="k"))
    with pytest.raises(Exists, match="name k is taken"):
        await do(store, nuspace.cell.restore(nuspace.Cell.from_id("a")))
    assert await store.read(Space.entries["p"].children["a"].removed_at.exists()) is True
    assert await listed(store) == ["other"]
    await do(
        store,
        nuspace.cell.remove(nuspace.Cell.from_id("b"))
        >> nuspace.cell.remove(nuspace.Cell.from_id("q")),
    )
    with pytest.raises(Removed):
        await do(store, nuspace.cell.restore(nuspace.Cell.from_id("b")))


# --- Links ------------------------------------------------------------------------------------


async def test_link_puts_a_cell_in_one_more_plane(plane):
    store = plane
    await do(store, cell("p", "a", name="teaser") >> cell("q", "x"))
    await unstamped(store, "p", "q", "a")
    await do(store, nuspace.cell.link(nuspace.Cell.from_id("a"), "q", before="x"))
    assert await listed(store, "q") == ["a", "x"]
    assert await stamped(store, "p", "q", "a") == [False, False, False]
    assert await relisted(store, "p", "q") == [False, True]
    # Named as it was reached, unless told; both paths reach one node.
    assert await store.read(names["q"].ids["teaser"]) == "a"
    assert await store.read(nu.list(Space.indexes.by_node["a"].ids.keys())) == ["p", "q"]
    assert await store.read(nuspace.Cell.from_path("/p/teaser").id) == "a"
    assert await store.read(nuspace.Cell.from_path("/q/teaser").id) == "a"
    await do(store, fixed.plane(ROOT, "s", id="r", name="r"))
    await do(store, nuspace.cell.link(nuspace.Cell.from_path("/q/teaser"), "r", name="t2"))
    assert await store.read(chain_term(nuspace.Cell.from_path("/r/t2"))) == [ROOT, "r", "a"]


async def test_a_linked_cells_write_stamps_no_parent(plane):
    store = plane
    await do(store, cell("p", "a") >> nuspace.cell.link(nuspace.Cell.from_id("a"), "q"))
    await unstamped(store, "a", "p", "q")
    await do(store, nuspace.cell.set_meta("a", {"x": 1}))
    assert await stamped(store, "a", "p", "q") == [True, False, False]
    assert await relisted(store, "p", "q") == [False, False]


async def test_removing_one_link_leaves_the_other(plane):
    store = plane
    await do(store, cell("p", "a") >> nuspace.cell.link(nuspace.Cell.from_id("a"), "q"))
    await do(store, nuspace.cell.remove(nuspace.Cell.from_entry("q", "a")))
    assert await listed(store, "q") == []
    assert await listed(store) == ["a"]
    assert await store.read(nuspace.cell.exists(nuspace.Cell.from_id("a"))) is True
    assert await store.read(nuspace.cell.exists(nuspace.Cell.from_entry([ROOT, "q", "a"]))) is False
    assert await store.read(nuspace.cell.exists(nuspace.Cell.from_entry([ROOT, "p", "a"]))) is True
    assert await store.read(nu.list(Space.removed.keys())) == ["q/a"]
    # Its canonical path follows the live entry.
    assert await store.read(path_of(chain_of("a"))) == "/p/a"
    # Gone once every entry is stamped.
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("a")))
    assert await store.read(nuspace.cell.exists(nuspace.Cell.from_id("a"))) is False
    # Restore one: it is back, through that plane only.
    await do(store, nuspace.cell.restore(nuspace.Cell.from_entry("q", "a")))
    assert await store.read(nuspace.cell.exists(nuspace.Cell.from_id("a"))) is True
    assert await store.read(path_of(chain_of("a"))) == "/q/a"


async def test_transferring_a_linked_cell_moves_only_the_entry_reached(plane):
    store = plane
    await do(
        store,
        fixed.plane(ROOT, "s", id="r", name="r")
        >> cell("p", "a")
        >> nuspace.cell.link(nuspace.Cell.from_id("a"), "q"),
    )
    await do(store, nuspace.cell.transfer(nuspace.Cell.from_path("/q/a"), "r"))
    assert await store.read(nu.list(Space.indexes.by_node["a"].ids.keys())) == ["p", "r"]
    assert await listed(store, "q") == []
    assert await listed(store, "r") == ["a"]
    with pytest.raises(Exists, match="on plane p already"):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_path("/r/a"), "p"))


async def test_link_refuses(plane):
    store = plane
    await do(
        store,
        cell("p", "a")
        >> cell("q", "n", name="a")
        >> fixed.plane("p", "s", id="k", name="k")
        >> cell("p", "gone")
        >> nuspace.cell.remove(nuspace.Cell.from_id("gone")),
    )
    with pytest.raises(Refused, match="plane k cannot be linked"):
        await do(store, nuspace.cell.link(nuspace.Cell.from_id("k"), "q"))
    with pytest.raises(Exists, match="cell a is on plane p already"):
        await do(store, nuspace.cell.link(nuspace.Cell.from_id("a"), "p"))
    with pytest.raises(Exists, match="name a is taken in plane q"):
        await do(store, nuspace.cell.link(nuspace.Cell.from_id("a"), "q"))
    with pytest.raises(Refused, match="cell n is not a plane"):
        await do(store, nuspace.cell.link(nuspace.Cell.from_id("a"), "n"))
    with pytest.raises(Missing):
        await do(store, nuspace.cell.link(nuspace.Cell.from_id("a"), "nope"))
    with pytest.raises(Missing):
        await do(store, nuspace.cell.link(nuspace.Cell.from_id("nope"), "q"))
    with pytest.raises(Removed):
        await do(store, nuspace.cell.link(nuspace.Cell.from_id("gone"), "q", name="g"))
    with pytest.raises(Refused, match="names"):
        await do(store, nuspace.cell.link(nuspace.Cell.from_id("a"), "q", name="a/b"))
    assert await listed(store, "q") == ["n"]


async def test_ops_by_path_act_on_the_entry_reached(plane):
    store = plane
    await do(
        store,
        cell("p", "a", name="notes")
        >> nuspace.cell.link(nuspace.Cell.from_id("a"), "q", name="also"),
    )
    await do(store, nuspace.cell.rename(nuspace.Cell.from_path("/q/also"), "renamed"))
    assert await store.read(names["q"].ids.extract()) == {"renamed": "a"}
    assert await store.read(names["p"].ids.extract()) == {"notes": "a"}
    await do(store, nuspace.cell.move(nuspace.Cell.from_path("/p/notes")))
    with pytest.raises(Missing, match="no cell nope under p"):
        await do(store, nuspace.cell.remove(nuspace.Cell.from_path("/p/nope")))


async def test_add_with_a_prog_records_a_spec_name_given(store):
    await do(store, fixed.plane(ROOT, "s", id="p"))
    await do(store, fixed.cell("p", "x = 1", id="c", spec="mine.counter", fabrics=[]))
    assert await store.read(Space.nodes["c"].spec) == "mine.counter"
    assert await store.read(nu.list(Space.indexes.by_spec["mine.counter"].ids.keys())) == ["c"]
