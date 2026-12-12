"""Specs: named entry points to an install, the one way in, called directly."""

from __future__ import annotations

import re
from types import SimpleNamespace

import pytest
from _support import fixed
from _support.made import MADE
from _support.specs import PLANE_SRC, TEXT_SRC, cell_install, plane_install
from nuverse.plane import Kept, state_of

import nu
import nuspace
from nu.lang import UNSET
from nuspace.shapes import ROOT, Space
from nuspace.specs import CellSpec, PlaneSpec, autoseed, cell_spec
from nuspace.specs import registry as reg


STORES = ("memory", "sqlite")

nodes = Space.nodes


async def kids(store, p):
    return await store.read(nuspace.plane.children(p))


async def cell_names(store, p):
    return [
        await store.read(nuspace.cell.title(nuspace.Cell.from_id(c))) for c in await kids(store, p)
    ]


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


SLUG = r"[a-z]+-[a-z]+-[1-9A-HJ-NP-Za-km-z]{6}"


async def test_install_makes_the_plane_in_its_parent_and_records_its_spec(store):
    spec = PlaneSpec("meter", "Meter", install=plane_install())
    await store.run(nuspace.atomic(fixed.plane(ROOT, "s", id="side", name="side")))
    m = await store.installed(spec, parent="side", name="Mine")
    assert await store.read(nuspace.Cell.from_path("/side/Mine").id) == m
    assert re.fullmatch(SLUG, m), m
    # The install records its own spec.
    assert await store.read(nodes[m].spec) == "meter"
    assert await store.read(Space.indexes.by_spec["meter"].ids.last()) == m
    held = state_of(Kept, m)
    assert await store.read(nu.List.of(held.editable, held.width)) == [True, "doc"]


async def test_install_with_no_name_names_the_plane_by_its_id(store):
    spec = PlaneSpec("meter", "Meter", install=plane_install())
    first = await store.installed(spec)
    second = await store.installed(spec, name="")
    assert first != second
    # No name wanted: its id, never the label.
    assert await store.read(nuspace.cell.title(nuspace.Cell.from_id(first))) == first
    assert await store.read(nuspace.cell.title(nuspace.Cell.from_id(second))) == second


async def test_install_hands_back_the_name(store):
    spec = PlaneSpec("meter", "Meter", install=plane_install(own="meter"))
    term = spec.install(spec, parent=ROOT, name=UNSET, id_into=UNSET, name_into=MADE)
    assert await store.made(term) == "meter"
    # Its own name taken: its id.
    again = await store.made(
        spec.install(spec, parent=ROOT, name=UNSET, id_into=MADE, name_into=UNSET)
    )
    assert await store.read(nuspace.cell.title(nuspace.Cell.from_id(again))) == again


async def test_a_cell_spec_installs_one_cell_in_the_plane(store):
    await store.run(nuspace.atomic(fixed.plane(ROOT, "s", id="p", name="p")))
    text = cell_spec("testing.text")
    c = await store.installed(text, parent="p")
    row = await store.read(nodes[c].extract())
    assert (row["spec"], row["classes"], row["prog"]) == ("testing.text", ["prose"], TEXT_SRC)
    assert await store.read(nuspace.cell.title(nuspace.Cell.from_id(c))) == "text"
    assert re.fullmatch(SLUG, c), c
    x = await store.installed(text, parent="p")
    assert await kids(store, "p") == [c, x]
    # Its short name taken: its id.
    assert await store.read(nuspace.cell.title(nuspace.Cell.from_id(x))) == x


async def test_an_install_nested_in_another_reads_its_own_placement(store):
    leaf = PlaneSpec("leaf", "Leaf", install=plane_install(cells=(("note", "n"),)))

    class Top(nu.Shape):
        id = nu.ObjectRef.slot()

    def outer(spec, *, parent, name, id_into, name_into):
        made = nuspace.atomic(
            nuspace.plane.add(parent, PLANE_SRC, name=name, spec="top", id_into=Top.id)
        )
        inner = leaf.install(
            leaf, parent=nu.Str(Top.id), name="Leaf", id_into=UNSET, name_into=UNSET
        )
        return nu.let(Top, made >> inner >> id_into.set(nu.Str(Top.id)), id="")

    t = await store.installed(PlaneSpec("top", "Top", install=outer), name="T")
    child = await store.read(nuspace.Cell.from_path("/T/Leaf").id)
    assert await store.read(nuspace.utils.tree.parent_of(child)) == t
    assert await store.read(nodes[child].spec) == "leaf"
    assert await cell_names(store, child) == ["note"]
    assert await store.read(nodes[t].spec) == "top"


async def test_install_with_no_parent_seeds(store):
    seen = []

    def mine(spec, **placement):
        seen.append(placement)
        return nuspace.atomic(fixed.plane(ROOT, "s", id="side", name="side"))

    spec = PlaneSpec("own", "Own", install=mine)
    await store.run(spec.install(spec, parent=UNSET, name=UNSET, id_into=UNSET, name_into=UNSET))
    assert seen == [{"parent": UNSET, "name": UNSET, "id_into": UNSET, "name_into": UNSET}]
    assert await store.read(nodes["side"].spec) == ""


async def test_autoseed_installs_only_the_specs_that_ask(store, monkeypatch):
    seeded = PlaneSpec("auto", "Auto", autoseed=True, install=plane_install(own="Auto"))
    not_seeded = PlaneSpec("manual", "Manual", install=plane_install())
    term = autoseed()
    # Built before anything is installed: which specs autoseed is read when it runs.
    planes = {"x.auto": seeded, "x.manual": not_seeded}
    fake = SimpleNamespace(registry=reg.Registry(planes=planes), names={})
    monkeypatch.setattr(reg, "_installed", lambda group=reg.GROUP: fake)
    await store.run(term)
    await store.run(term)
    assert await cell_names(store, ROOT) == ["Auto"]


async def test_plane_and_cell_add_record_a_spec_name(store):
    await store.run(nuspace.atomic(fixed.plane(ROOT, "s", id="p", spec="by.hand")))
    await store.run(nuspace.atomic(fixed.cell("p", "s", id="c", spec="by.hand")))
    assert await store.read(Space.indexes.by_spec["by.hand"].ids.extract()) == {
        "p": True,
        "c": True,
    }
