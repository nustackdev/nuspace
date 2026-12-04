"""Specs: the recipe data, and making nodes from it through ``plane.add(spec=)`` and ``cell.add(spec=)``."""

from __future__ import annotations

import pytest
from _support.made import MADE
from _support.specs import PLANE_SRC, TEXT_SRC

import nu
import nuspace
import nustd.kv
from nuspace.errors import Exists, Missing
from nuspace.ops.interactions import Fabrics
from nuspace.shapes import ROOT, Space, State
from nuspace.specs import CellSpec, PlaneSpec, WebOptions, autoseed, install
from nuspace.specs import registry as reg
from nuspace.web.shapes import Web


STORES = ("memory", "sqlite")

nodes = Space.nodes


#: A source that draws: its built term holds a ui ref.
UI_SRC = "import nustd.ui\n\n\ndef out(cell):\n    return nustd.ui.StatRef(cell).set_label('n')\n"


def bracketed_builds(term):
    """The prog builds (``Fabrics``) in ``term``: all of them, and those inside a kv bracket."""
    builds = nu.tree.find(term, lambda n: isinstance(n, Fabrics))
    brackets = nu.tree.find(
        term, lambda n: isinstance(n, (nustd.kv.Transaction, nustd.kv.Snapshot))
    )
    inside = [b for br in brackets for b in nu.tree.find(br, lambda n: isinstance(n, Fabrics))]
    return builds, inside


async def kids(store, p):
    return await store.read(nuspace.plane.children(p))


async def cell_names(store, p):
    return [await store.read(nuspace.cell.title(c)) for c in await kids(store, p)]


def cells(*names):
    return tuple(CellSpec(n, n.title(), n) for n in names)


def test_plane_spec_requires_a_prog_and_nests_cell_specs():
    with pytest.raises(TypeError, match="prog"):
        PlaneSpec("x", "X")  # type: ignore[call-arg]
    with pytest.raises(ValueError, match="prog is required"):
        PlaneSpec("x", "X", prog="")
    with pytest.raises(TypeError, match="CellSpecs"):
        PlaneSpec("x", "X", cells=(("a", "src"),), prog=PLANE_SRC)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="tuple"):
        PlaneSpec("x", "X", classes="web", prog=PLANE_SRC)  # type: ignore[arg-type]
    spec = PlaneSpec("x", "X", prog=PLANE_SRC)
    assert (spec.cells, spec.planes, spec.classes, spec.autoseed, spec.install) == (
        (),
        (),
        (),
        False,
        None,
    )


def test_cell_spec_default_is_one_of_its_classes():
    assert CellSpec("x", "X", "").classes == ()
    with pytest.raises(ValueError, match="default_for"):
        CellSpec("x", "X", "", default_for=("prose",))
    with pytest.raises(TypeError, match="tuples"):
        CellSpec("x", "X", "", classes="prose")  # type: ignore[arg-type]


async def test_add_plane_makes_the_whole_tree_named_and_placed(store):
    leaf = PlaneSpec("leaf", "Leaf", cells=cells("note"), prog=PLANE_SRC)
    spec = PlaneSpec(
        "tracker",
        "Tracker",
        icon="list",
        meta={"k": 1},
        cells=(CellSpec("form", "Form", "f", classes=("prose",)), *cells("list")),
        planes=(leaf,),
        classes=("board",),
        prog=PLANE_SRC,
    )
    top = await store.made(nuspace.plane.add(ROOT, spec=spec, into=MADE))
    row = await store.read(nodes[top].extract())
    assert {k: row[k] for k in ("kind", "icon", "spec", "prog", "meta", "classes")} == {
        "kind": "plane",
        "icon": "lucide:list",
        "spec": "tracker",
        "prog": PLANE_SRC,
        "meta": {"k": 1},
        "classes": ["board"],
    }
    assert await store.read(nuspace.cell.title(top)) == "Tracker"
    assert await cell_names(store, top) == ["form", "list", "Leaf"]
    child = await store.read(nuspace.at("/Tracker/Leaf").id)
    assert await store.read(nodes[child].spec) == "leaf"
    assert await cell_names(store, child) == ["note"]
    # Siblings find each other by path, not by a list in state.
    form = await store.read(nuspace.at("/Tracker/form").id)
    assert await store.read(nodes[form].classes) == ["prose"]
    assert await store.read(nuspace.at("/Tracker/Leaf/note").path) == "/Tracker/Leaf/note"
    assert await store.read(Space.indexes.by_spec["tracker"].ids.last()) == top
    assert await store.read(State.nodes.extract()) == {}
    # No web= here: no view row (it shows with the defaults).
    assert await store.read(Web.views.contains(top)) is False


async def test_add_plane_writes_the_view_and_names_it(store):
    spec = PlaneSpec("meter", "Meter", web=WebOptions(width="board"), prog=PLANE_SRC)
    p = await store.made(nuspace.plane.add(ROOT, spec=spec, id="m1", name="Mine", into=MADE))
    assert p == "m1"
    assert await store.read(nuspace.cell.title("m1")) == "Mine"
    assert await store.read(Web.views["m1"].extract()) == {"editable": True, "width": "board"}
    # The label when free, else a generated name: never a clash.
    first = await store.made(nuspace.plane.add(ROOT, spec=spec, into=MADE))
    second = await store.made(nuspace.plane.add(ROOT, spec=spec, into=MADE))
    assert await store.read(nuspace.cell.title(first)) == "Meter"
    assert len((await store.read(nuspace.cell.title(second))).split("-")) == 3
    with pytest.raises(Exists, match="name Mine is taken"):
        await store.run(nuspace.plane.add(ROOT, spec=spec, name="Mine"))


class Kept(nu.Shape):
    """Where a program keeps the plane it made, in State: a kv ``into``."""

    plane = nustd.kv.StrRef.slot()


async def test_add_plane_sets_a_kv_into_in_its_own_commit(store):
    spec = PlaneSpec("t", "T", cells=cells("a"), web=WebOptions(), prog=PLANE_SRC)
    into = Kept.plane.with_parent(State.nodes[ROOT])
    await store.run(nuspace.plane.add(ROOT, spec=spec, into=into))
    top = await store.read(into)
    assert await store.read(nodes[top].spec) == "t"
    # The step after it ran too: its view.
    assert await store.read(Web.views.contains(top)) is True


async def test_add_plane_by_registered_name_and_placed(store):
    plain = PlaneSpec("x", "X", prog=PLANE_SRC)
    await store.run(
        nuspace.plane.add(ROOT, spec=plain, id="a", name="a")
        >> nuspace.plane.add(ROOT, spec=plain, id="c", name="c")
    )
    await store.run(nuspace.plane.add(ROOT, spec="testing.jobs", id="b", before="c"))
    assert await kids(store, ROOT) == ["a", "b", "c"]
    assert await store.read(nodes["b"].spec) == "testing.jobs"
    assert await cell_names(store, "b") == ["list"]
    assert await store.read(nodes[(await kids(store, "b"))[0]].prog) == TEXT_SRC
    with pytest.raises(Missing, match="no plane spec"):
        nuspace.plane.add(ROOT, spec="testing.nope")


async def test_add_plane_writes_nothing_when_the_space_commit_fails(store):
    spec = PlaneSpec(
        "t",
        "T",
        cells=cells("a"),
        planes=(PlaneSpec("k", "K", prog=PLANE_SRC),),
        prog=PLANE_SRC,
    )
    with pytest.raises(Missing):
        await store.run(nuspace.plane.add("nope", spec=spec))
    assert await kids(store, ROOT) == []
    assert await store.read(nu.list(nodes.keys())) == [ROOT]


async def test_add_cell_from_a_spec_or_its_name(store):
    await store.run(nuspace.atomic(nuspace.plane.add(ROOT, "s", id="p", name="p")))
    c = await store.made(nuspace.atomic(nuspace.cell.add("p", spec="testing.text", into=MADE)))
    row = await store.read(nodes[c].extract())
    assert (row["spec"], row["classes"], row["prog"]) == ("testing.text", ["prose"], TEXT_SRC)
    assert await store.read(nuspace.cell.title(c)) == "text"
    assert await store.read(Space.indexes.by_spec["testing.text"].ids.last()) == c
    plain = CellSpec("loose", "Loose", "src")
    await store.run(nuspace.atomic(nuspace.cell.add("p", spec=plain, id="x", before=c)))
    assert await kids(store, "p") == ["x", c]
    assert await store.read(nodes["x"].spec) == "loose"
    # Its short name taken: a generated one.
    again = await store.made(nuspace.atomic(nuspace.cell.add("p", spec="testing.text", into=MADE)))
    assert len((await store.read(nuspace.cell.title(again))).split("-")) == 3
    with pytest.raises(Missing, match="no cell spec"):
        nuspace.cell.add("p", spec="testing.nope")
    with pytest.raises(TypeError, match="not a spec"):
        nuspace.cell.add("p", "src", spec=plain)


async def test_classes_given_with_a_spec_go_on_top_of_its_own_once_each(store):
    await store.run(nuspace.atomic(nuspace.plane.add(ROOT, "s", id="p", name="p")))
    add = nuspace.cell.add("p", spec="testing.text", classes=["web", "prose"], into=MADE)
    c = await store.made(nuspace.atomic(add))
    assert await store.read(nodes[c].classes) == ["prose", "web"]
    with pytest.raises(TypeError, match="classes as a list"):
        nuspace.cell.add("p", spec="testing.text", classes=nu.List(["web"]))


async def test_add_plane_works_out_every_prog_s_fabrics_before_its_brackets(store):
    leaf = PlaneSpec("leaf", "Leaf", cells=(CellSpec("stat", "Stat", UI_SRC),), prog=PLANE_SRC)
    spec = PlaneSpec(
        "t",
        "T",
        cells=(CellSpec("stat", "Stat", UI_SRC), CellSpec("note", "Note", "n")),
        planes=(leaf,),
        prog=PLANE_SRC,
    )
    term = nuspace.plane.add(ROOT, spec=spec, into=MADE)
    builds, inside = bracketed_builds(term)
    # Two planes' progs and three cells'.
    assert (len(builds), inside) == (5, [])
    await store.made(term)
    for path, used in (("/T/stat", ["ui"]), ("/T/note", []), ("/T/Leaf/stat", ["ui"])):
        found = await store.read(nuspace.at(path).id)
        assert await store.read(nodes[found].fabrics) == used, path


async def test_add_cell_works_out_the_fabrics_in_a_step_of_its_own(store):
    await store.run(nuspace.atomic(nuspace.plane.add(ROOT, "s", id="p", name="p")))
    drawn = CellSpec("stat", "Stat", UI_SRC)
    term = nuspace.bracketed(nuspace.cell.add("p", spec=drawn, into=MADE))
    builds, inside = bracketed_builds(term)
    assert (len(builds), inside) == (1, [])
    c = await store.made(term)
    assert c.startswith("c_")
    assert await store.read(nodes[c].fabrics) == ["ui"]
    # Given fabrics: no build at all, stored as given.
    given = nuspace.cell.add("p", spec=drawn, id="x", fabrics=[])
    assert nu.tree.find(given, lambda n: isinstance(n, Fabrics)) == []
    await store.run(nuspace.atomic(given))
    assert await store.read(nodes["x"].fabrics) == []


async def test_the_default_install_puts_the_plane_under_root_once(store):
    spec = PlaneSpec("seeded", "Seeded", cells=cells("a"), prog=PLANE_SRC)
    await store.run(install(spec))
    await store.run(install(spec))
    (made,) = await kids(store, ROOT)
    assert await store.read(nuspace.cell.title(made)) == "Seeded"
    assert await store.read(nodes[made].spec) == "seeded"


async def test_a_spec_brings_its_own_install_tree(store):
    def mine(spec, **placement):
        assert placement == {"id": None, "parent": None, "name": None}
        return nuspace.atomic(
            nuspace.plane.add(ROOT, "s", id="side", name="side")
        ) >> nuspace.plane.add("side", spec=spec, name="inside")

    spec = PlaneSpec("own", "Own", install=mine, prog=PLANE_SRC)
    await store.run(install(spec))
    assert await store.read(nuspace.at("/side/inside").path) == "/side/inside"


async def test_autoseed_installs_only_the_specs_that_ask(store, monkeypatch):
    seeded = PlaneSpec("auto", "Auto", autoseed=True, prog=PLANE_SRC)
    not_seeded = PlaneSpec("manual", "Manual", prog=PLANE_SRC)
    fake = reg._Installed(
        reg.Registry(planes={"x.auto": seeded, "x.manual": not_seeded}), names={}, kinds={}
    )
    monkeypatch.setattr(reg, "_installed", lambda group=reg.GROUP: fake)
    await store.run(autoseed())
    await store.run(autoseed())
    assert await cell_names(store, ROOT) == ["Auto"]


async def test_install_with_a_placement_makes_the_plane_there(store):
    """The web's ``+``: the browser's id, parent and name, never the seeding dedup."""
    spec = PlaneSpec("meter", "Meter", prog=PLANE_SRC)
    await store.run(nuspace.atomic(nuspace.plane.add(ROOT, "s", id="side", name="side")))
    await store.run(install(spec, id="m1", parent="side", name="Mine"))
    await store.run(install(spec, id="m2", parent="side", name="Again"))
    assert await store.read(nuspace.at("/side/Mine").id) == "m1"
    assert await store.read(nuspace.at("/side/Again").id) == "m2"

    seen = []

    def own(spec, **placement):
        seen.append(placement)
        return nuspace.plane.add(placement["parent"], spec=spec, id=placement["id"])

    custom = PlaneSpec("own", "Own", install=own, prog=PLANE_SRC)
    await store.run(install(custom, id="o1", parent="side", name="Own"))
    assert seen == [{"id": "o1", "parent": "side", "name": "Own"}]
    assert await store.read(nuspace.cell.exists("o1")) is True
