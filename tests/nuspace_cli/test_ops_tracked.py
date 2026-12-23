"""The core ops tell telemetry what they made, by hand, from a spec or by nuspace, and what they removed.

A removal or a restore tells the cell it acts on, by kind: a plane's
subtree goes along without a write, so without an event of its own.
"""

from __future__ import annotations

import pytest
from _support import fixed
from _support.specs import plane_install

import nu
import nuspace
from nuspace import _telemetry
from nuspace.errors import Exists
from nuspace.ops import node
from nuspace.specs import PlaneSpec


ROOT = "root"


def plane(id, parent=ROOT, **kw):
    return fixed.plane(parent, "src", id=id, name=id, **kw)


def cell(p, id, **kw):
    return fixed.cell(p, "src", id=id, name=id, **kw)


@pytest.fixture
def told(monkeypatch):
    events: list[str] = []
    monkeypatch.setattr(_telemetry, "track", events.append)
    return events


async def do(store, term):
    return await store.run(nuspace.atomic(term))


async def test_made_by_hand_is_told_plain(store, told):
    await do(
        store,
        plane("a") >> plane("b", parent="a") >> cell("a", "c1") >> cell("b", "c2", fabrics=[]),
    )
    assert sorted(told) == ["cell_created"] * 2 + ["plane_created"] * 2


async def test_made_from_a_spec_is_told_as_spec(store, told):
    notes = PlaneSpec("notes", "Notes", install=plane_install(cells=(("body", "src"),)))
    a = await store.installed(notes, parent=ROOT)
    await do(store, cell(a, "c1", origin="spec") >> cell(a, "c2", spec="x.chart"))
    # The install records its spec on the plane, not on its cells.
    assert sorted(told) == ["cell_created"] + ["cell_created_spec"] * 2 + ["plane_created_spec"]


async def test_made_by_nuspace_is_told_as_system_over_spec(store, told):
    await do(store, plane("s", system=True) >> cell("s", "c", origin="system"))
    await do(store, plane("n", spec="x.n", origin="system"))
    assert sorted(told) == ["cell_created_system"] + ["plane_created_system"] * 2


async def test_args_known_only_when_run_pick_the_event_then(store, told):
    await do(
        store,
        plane("s", system=nu.Bool(True))
        >> node.add("plane", ROOT, "src", _id="a", name="a", spec=nu.Str("pkg.notes"))
        >> node.add(
            "plane", ROOT, "src", _id="b", name="b", system=nu.Bool(False), spec=nu.Str("")
        ),
    )
    assert sorted(told) == ["plane_created", "plane_created_spec", "plane_created_system"]


async def test_an_origin_known_only_when_run_picks_the_event_then(store, told):
    await do(store, plane("a") >> plane("b", parent="a"))
    await do(
        store,
        cell("a", "c1", origin=nu.Str("sys") + "tem") >> cell("b", "c2", origin=nu.Str("spec")),
    )
    assert sorted(told) == ["cell_created_spec", "cell_created_system"] + ["plane_created"] * 2


async def test_removing_tells_the_cell_removed_by_its_kind(store, told):
    await do(
        store,
        plane("a")
        >> plane("b", parent="a")
        >> cell("a", "c1")
        >> cell("b", "c2")
        >> cell("b", "c3"),
    )
    told.clear()
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("c3")))
    assert told == ["cell_removed"]
    told.clear()
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("a")))
    assert told == ["plane_removed"]


async def test_a_refused_op_tells_nothing(store, told):
    await do(store, plane("a"))
    told.clear()
    with pytest.raises(Exists):
        await do(store, plane("a"))
    assert told == []


def test_every_told_event_may_be_sent():
    for what in ("plane", "cell"):
        for suffix in ("", "_spec", "_system"):
            assert f"{what}_created{suffix}" in _telemetry.EVENTS
        assert f"{what}_removed" in _telemetry.EVENTS


async def test_restoring_tells_the_cell_brought_back(store, told):
    await do(store, plane("a") >> plane("b", parent="a") >> cell("a", "c1") >> cell("b", "c2"))
    await do(
        store,
        nuspace.cell.remove(nuspace.Cell.from_id("c1"))
        >> nuspace.cell.remove(nuspace.Cell.from_id("a")),
    )
    told.clear()
    await do(store, nuspace.cell.restore(nuspace.Cell.from_id("a")))
    assert told == ["plane_restored"]
    told.clear()
    await do(store, nuspace.cell.restore(nuspace.Cell.from_id("c1")))
    assert told == ["cell_restored"]
