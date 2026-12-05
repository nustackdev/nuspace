"""Specs: named entry points to an install, and :func:`nuspace.specs.install`, the one way in."""

from __future__ import annotations

import pytest
from _support.made import MADE
from _support.specs import PLANE_SRC, TEXT_SRC, cell_install, plane_install

import nu
import nuspace
import nustd.kv
from nuspace.shapes import ROOT, Space, State
from nuspace.specs import CellSpec, PlaneSpec, autoseed, cell_spec, install
from nuspace.specs import registry as reg
from nuspace.web.shapes import Web


STORES = ("memory", "sqlite")

nodes = Space.nodes


async def kids(store, p):
    return await store.read(nuspace.plane.children(p))


async def cell_names(store, p):
    return [await store.read(nuspace.cell.title(c)) for c in await kids(store, p)]


def test_a_spec_is_its_fields_and_an_install():
    with pytest.raises(TypeError, match="install"):
        PlaneSpec("x", "X")  # type: ignore[call-arg]
    with pytest.raises(TypeError, match="install"):
        CellSpec("x", "X")  # type: ignore[call-arg]
    with pytest.raises(TypeError, match="tuple"):
        PlaneSpec("x", "X", tags="web", install=plane_install())  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="tuple"):
        CellSpec("x", "X", tags="prose", install=cell_install("s"))  # type: ignore[arg-type]
    spec = PlaneSpec("x", "X", install=plane_install())
    assert (spec.group, spec.icon, spec.description, spec.tags, spec.autoseed) == (
        "",
        "",
        "",
        (),
        False,
    )
    assert cell_spec("testing.text").tags == ("default-for-prose",)


async def test_install_with_a_placement_makes_the_plane_there_and_records_the_spec(store):
    spec = PlaneSpec("meter", "Meter", install=plane_install())
    await store.run(nuspace.atomic(nuspace.plane.add(ROOT, "s", id="side", name="side")))
    await store.run(install(spec, id="m1", parent="side", name="Mine"))
    assert await store.read(nuspace.at("/side/Mine").id) == "m1"
    # The install recorded nothing: the caller did.
    assert await store.read(nodes["m1"].spec) == "meter"
    assert await store.read(Space.indexes.by_spec["meter"].ids.last()) == "m1"
    assert await store.read(Web.views["m1"].extract()) == {"editable": True, "width": "doc"}


async def test_install_mints_the_id_and_sets_into(store):
    spec = PlaneSpec("meter", "Meter", install=plane_install())
    first = await store.made(install(spec, parent=ROOT, into=MADE))
    assert first.startswith("p_")
    # No name wanted: the install's pick, here a generated one, never the label.
    assert len((await store.read(nuspace.cell.title(first))).split("-")) == 3
    assert await store.read(nodes[first].spec) == "meter"
    # A kv ref is its own commit.
    into = Kept.plane.with_parent(State.nodes[ROOT])
    await store.run(install(spec, parent=ROOT, into=into))
    second = await store.read(into)
    assert second != first
    assert len((await store.read(nuspace.cell.title(second))).split("-")) == 3


class Kept(nu.Shape):
    """Where a program keeps the plane it made, in State: a kv ``into``."""

    plane = nustd.kv.StrRef.slot()


async def test_install_keeps_a_spec_the_install_recorded_and_skips_a_node_never_made(store):
    def recorded(spec, *, id, parent, name):
        del spec, name
        return nuspace.atomic(nuspace.plane.add(parent, "s", id=id, spec="other"))

    def nothing(spec, **placement):
        del spec, placement
        return nu.Noop()

    await store.run(install(PlaneSpec("own", "Own", install=recorded), id="a", parent=ROOT))
    assert await store.read(nodes["a"].spec) == "other"
    assert await store.read(Space.indexes.by_spec.contains("own")) is False
    await store.run(install(PlaneSpec("gone", "Gone", install=nothing), id="b", parent=ROOT))
    assert await store.read(nodes.contains("b")) is False


async def test_a_cell_spec_installs_one_cell_in_the_plane(store):
    await store.run(nuspace.atomic(nuspace.plane.add(ROOT, "s", id="p", name="p")))
    c = await store.made(install(cell_spec("testing.text"), parent="p", into=MADE))
    row = await store.read(nodes[c].extract())
    assert (row["spec"], row["classes"], row["prog"]) == ("testing.text", ["prose"], TEXT_SRC)
    assert await store.read(nuspace.cell.title(c)) == "text"
    assert c.startswith("c_")
    await store.run(install(cell_spec("testing.text"), id="x", parent="p"))
    assert await kids(store, "p") == [c, "x"]
    # Its short name taken: a generated one.
    assert len((await store.read(nuspace.cell.title("x"))).split("-")) == 3


async def test_an_install_nested_in_another_reads_its_own_placement(store):
    leaf = PlaneSpec("leaf", "Leaf", install=plane_install(cells=(("note", "n"),)))

    def outer(spec, *, id, parent, name):
        made = nuspace.atomic(nuspace.plane.add(parent, PLANE_SRC, id=id, name=name))
        return made >> install(leaf, parent=id, name="Leaf")

    await store.run(install(PlaneSpec("top", "Top", install=outer), id="t", parent=ROOT, name="T"))
    child = await store.read(nuspace.at("/T/Leaf").id)
    assert await store.read(nuspace.utils.tree.parent_of(child)) == "t"
    assert await store.read(nodes[child].spec) == "leaf"
    assert await cell_names(store, child) == ["note"]
    assert await store.read(nodes["t"].spec) == "top"


async def test_install_with_no_placement_seeds_and_records_nothing(store):
    seen = []

    def mine(spec, **placement):
        seen.append(placement)
        return nuspace.atomic(nuspace.plane.add(ROOT, "s", id="side", name="side"))

    await store.run(install(PlaneSpec("own", "Own", install=mine)))
    assert seen == [{"id": None, "parent": None, "name": None}]
    assert await store.read(nodes["side"].spec) == ""
    with pytest.raises(TypeError, match="into"):
        install(PlaneSpec("own", "Own", install=mine), into=MADE)


async def test_autoseed_installs_only_the_specs_that_ask(store, monkeypatch):
    seeded = PlaneSpec("auto", "Auto", autoseed=True, install=plane_install(own="Auto"))
    not_seeded = PlaneSpec("manual", "Manual", install=plane_install())
    fake = reg._Installed(
        reg.Registry(planes={"x.auto": seeded, "x.manual": not_seeded}), names={}, kinds={}
    )
    monkeypatch.setattr(reg, "_installed", lambda group=reg.GROUP: fake)
    await store.run(autoseed())
    await store.run(autoseed())
    assert await cell_names(store, ROOT) == ["Auto"]


async def test_plane_and_cell_add_record_a_spec_name(store):
    await store.run(nuspace.atomic(nuspace.plane.add(ROOT, "s", id="p", spec="by.hand")))
    await store.run(nuspace.atomic(nuspace.cell.add("p", "s", id="c", spec="by.hand")))
    assert await store.read(Space.indexes.by_spec["by.hand"].ids.extract()) == {
        "p": True,
        "c": True,
    }
