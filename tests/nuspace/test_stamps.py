"""Every stamp belongs to its Shape and means one thing: each op moves its own stamps and nothing else.

Three stamps: a node's ``modified_at`` (a write to its own slots), its
``prog_version`` (a write to its prog), a plane's ``Children.modified_at``
(a write to its entries). For each op, every stamp in a small space is
zeroed or recorded, the op runs, and the set that moved must be exactly
the expected one: nothing travels to a parent, an entry write stamps no
node.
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


#: ``(name, setup, op, nodes stamped, planes' children stamped, prog versions moved)``.
CASES = [
    ("cell.add", None, fixed.cell("k", SRC, id="n", name="n"), set(), {"k"}, set()),
    ("plane.add", None, fixed.plane("p", SRC, id="n", name="n"), set(), {"p"}, set()),
    ("link", None, nuspace.cell.link(_cell("c"), "r"), set(), {"r"}, set()),
    ("move", None, nuspace.cell.move(_cell("a"), after="k"), set(), {"p"}, set()),
    ("transfer", None, nuspace.cell.transfer(_cell("k"), "r"), set(), {"p", "r"}, set()),
    ("rename", None, nuspace.cell.rename(_cell("a"), "b"), set(), {"p"}, set()),
    (
        "rename a link",
        None,
        nuspace.cell.rename(nuspace.Cell.from_entry("q", "a"), "b"),
        set(),
        {"q"},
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


async def _moved(store):
    """Which node stamps, children stamps and prog versions are set now, after :func:`_zeroed`."""
    nodes = {n for n in NODES if await store.read(Space.nodes[n].modified_at) > 0}
    listed = {p for p in PLANES if await store.read(Space.entries[p].modified_at) > 0}
    return nodes, listed


async def _zeroed(store):
    zero = [Space.nodes[n].modified_at.set(0.0) for n in NODES]
    zero += [Space.entries[p].modified_at.set(0.0) for p in PLANES]
    await _do(store, nu.Sequential(*zero))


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
    await _do(store, op)
    assert await _moved(store) == (nodes, listed)
    after = await _versions(store)
    assert {n for n in NODES if after[n] != before[n]} == progs
