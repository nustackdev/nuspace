"""Every stamp belongs to its Shape and means one thing: each op moves its own stamps and nothing else.

Two stamps: a node's ``modified_at`` (a write to its own slots) and its
``prog_version`` (a write to its prog); beside them a plane's live counts
(``Children.cell_count``, ``.plane_count``), moved by an entry joining or
leaving. For each op, every stamp in a small space is zeroed or recorded,
the op runs, and the set that moved must be exactly the expected one:
nothing travels to a parent, an entry write stamps no node, a rename or a
move counts nothing.
"""

from __future__ import annotations

import pytest
from _support import fixed

import nu
import nuspace
from nuspace.shapes import ROOT, Space


STORES = ("memory", "sqlite")

#: A prog no build runs: not python, so it uses no fabric.
SRC = "s"

PLANES = (ROOT, "p", "q", "r", "k")
NODES = (*PLANES, "a", "c")


def _space() -> nu.Nu:
    """``/p`` holding cell ``a`` and plane ``k`` (holding cell ``c``), ``/q`` linking ``a``, ``/r`` a bystander."""
    return (
        fixed.plane(ROOT, SRC, id="p", name="p")
        >> fixed.plane(ROOT, SRC, id="q", name="q")
        >> fixed.plane(ROOT, SRC, id="r", name="r")
        >> fixed.cell("p", SRC, id="a", name="a")
        >> fixed.plane("p", SRC, id="k", name="k")
        >> fixed.cell("k", SRC, id="c", name="c")
        >> nuspace.cell.link(nuspace.Cell.from_id("a"), "q")
    )


def _cell(node: str) -> nuspace.Cell:
    return nuspace.Cell.from_id(node)


#: ``(name, setup, op, nodes stamped, planes whose counts moved, prog versions moved)``.
CASES = [
    ("cell.add", None, fixed.cell("k", SRC, id="n", name="n"), set(), {"k"}, set()),
    ("plane.add", None, fixed.plane("p", SRC, id="n", name="n"), set(), {"p"}, set()),
    ("link", None, nuspace.cell.link(_cell("c"), "r"), set(), {"r"}, set()),
    ("move", None, nuspace.cell.move(_cell("a"), after="k"), set(), set(), set()),
    ("transfer", None, nuspace.cell.transfer(_cell("k"), "r"), set(), {"p", "r"}, set()),
    ("rename", None, nuspace.cell.rename(_cell("a"), "b"), set(), set(), set()),
    (
        "rename a link",
        None,
        nuspace.cell.rename(nuspace.Cell.from_entry("q", "a"), "b"),
        set(),
        set(),
        set(),
    ),
    ("remove", None, nuspace.cell.remove(_cell("c")), set(), {"k"}, set()),
    (
        "restore",
        nuspace.cell.remove(_cell("c")),
        nuspace.cell.restore(_cell("c")),
        set(),
        {"k"},
        set(),
    ),
    ("remove a plane", None, nuspace.cell.remove(_cell("k")), set(), {"p"}, set()),
    ("set_prog", None, nuspace.cell.set_prog("a", "t"), {"a"}, set(), {"a"}),
    ("set_prog of a plane", None, nuspace.cell.set_prog("k", "t"), {"k"}, set(), {"k"}),
    ("set_meta", None, nuspace.cell.set_meta("a", {"x": 1}), {"a"}, set(), set()),
    ("set_icon", None, nuspace.cell.set_icon("k", "lucide:star"), {"k"}, set(), set()),
    ("set_classes", None, nuspace.cell.set_classes("p", ["web"]), {"p"}, set(), set()),
]


async def _do(store, term):
    return await store.run(nuspace.atomic(term))


async def _stamped(store):
    """Which node stamps are set now, after :func:`_zeroed`."""
    return {n for n in NODES if await store.read(Space.nodes[n].modified_at) > 0}


async def _counts(store):
    return {p: await store.read(nuspace.plane.counts(p)) for p in PLANES}


async def _zeroed(store):
    await _do(store, nu.Sequential(*[Space.nodes[n].modified_at.set(0.0) for n in NODES]))


async def _versions(store):
    return {n: await store.read(Space.nodes[n].prog_version) for n in NODES}


@pytest.mark.parametrize(
    ("setup", "op", "nodes", "listed", "progs"),
    [c[1:] for c in CASES],
    ids=[c[0] for c in CASES],
)
async def test_each_op_moves_its_own_stamps_and_nothing_else(
    store, setup, op, nodes, listed, progs
):
    await _do(store, _space())
    if setup is not None:
        await _do(store, setup)
    await _zeroed(store)
    before = await _versions(store)
    counted = await _counts(store)
    await _do(store, op)
    now = await _counts(store)
    assert await _stamped(store) == nodes
    assert {p for p in PLANES if now[p] != counted[p]} == listed
    after = await _versions(store)
    assert {n for n in NODES if after[n] != before[n]} == progs
