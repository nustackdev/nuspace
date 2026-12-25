"""What the ops touch in the store: the keys they write, and that the space may grow around them."""

from __future__ import annotations

import pytest

import nu
import nustd.kv as kv
from nuspace.cell import (
    Cell,
    add,
    attach,
    del_attribute,
    detach,
    edit,
    make,
    set_attribute,
    set_content,
)
from nuspace.store import ROOT, init_space


N0, N1, N9 = (Cell.from_path(path) for path in ("/n0", "/n1", "/n9"))

OPS = {
    "init_space": init_space(),
    "make": make(),
    "add": add(ROOT, "new"),
    "add first": add(ROOT, "new", first=True),
    "add before": add(ROOT, "new", before=N1),
    "add after": add(ROOT, "new", after=N1),
    "attach last": attach(N1, ROOT),
    "attach first": attach(N1, ROOT, first=True),
    "attach before": attach(N1, ROOT, before=N9),
    "attach after": attach(N1, ROOT, after=N9),
    "attach elsewhere": attach(N1, N0),
    "attach into a full one": edit(N0, name="new") >> attach(Cell.from_path("/new"), N1),
    "detach": detach(N1),
    "detach and attach": detach(N1) >> attach(N1.at("/n0"), ROOT),
    "edit": edit(N1, name="new", cls=["web"], attributes={"size": 1}),
    "set_attribute": set_attribute(N1, "size", 1),
    "del_attribute": del_attribute(N1, "size"),
    "set_content": set_content(N1, "x.other", "1"),
    "add with a spec": add(ROOT, "new", spec="x.spec", version="1"),
}


@pytest.mark.parametrize("op", OPS)
def test_an_op_costs_the_same_in_a_large_space(small_and_large, op):
    """Among 20 and among 500 siblings, with 20 and with 500 cells below, all of one Spec.

    Nothing is committed.
    """
    calls = []
    for space in small_and_large:
        with pytest.raises(ZeroDivisionError):
            space.trace(kv.atomic(OPS[op] >> nu.Raise("undo", exc_cls=ZeroDivisionError)))
        calls.append(space.calls)
    small, large = calls
    assert large <= small * 1.2


ideas, team = Cell.from_path("/team/ideas"), Cell.from_path("/team")

#: The records each op writes: by the names of the cells, or with ``new`` for the one it makes.
RECORDS = {
    "make": (
        make(),
        {
            "nodes new",
            "nodes new cls",
            "nodes new attributes",
            "entries new",
            "entries new children",
            "indexes by_name new",
            "indexes detached new",
        },
    ),
    "add": (
        add(team, "x"),
        {
            "nodes new",
            "nodes new name",
            "nodes new cls",
            "nodes new attributes",
            "entries new",
            "entries new children",
            "entries team children",
            "indexes by_name new",
            "indexes by_name team",
            "indexes parents new",
        },
    ),
    "move": (
        attach(ideas, ROOT),
        {
            "entries team children",
            "entries root children",
            "indexes by_name team",
            "indexes by_name root",
            "indexes parents ideas",
        },
    ),
    "reorder": (
        attach(ideas, team),
        {"entries team children", "indexes by_name team", "indexes parents ideas"},
    ),
    "detach": (
        detach(ideas),
        {
            "entries team children",
            "indexes by_name team",
            "indexes parents ideas",
            "indexes detached ideas",
        },
    ),
    "rename": (edit(ideas, name="x"), {"nodes ideas name", "indexes by_name team"}),
    "the same name": (edit(ideas, name="ideas"), set()),
    "class": (edit(ideas, cls=["web"]), {"nodes ideas cls"}),
    "attributes": (edit(ideas, attributes={"size": 1}), {"nodes ideas attributes"}),
    "set_attribute": (set_attribute(ideas, "size", 1), {"nodes ideas attributes"}),
    "del_attribute": (del_attribute(ideas, "size"), set()),
    "nothing": (edit(ideas), set()),
    "first content": (
        set_content(ideas, "x.spec", "1"),
        {
            "content ideas",
            "content ideas spec",
            "content ideas version",
            "content ideas args",
            "indexes by_spec x.spec",
        },
    ),
}


@pytest.mark.parametrize("op", RECORDS)
async def test_an_op_writes_these_records_and_no_other(traced, op):
    """``ideas`` has a cell in it, and that one is never written."""
    op, records = RECORDS[op]
    traced.trace(add(ROOT, "team") >> add(team, "ideas") >> add(ideas, "deep"))
    nodes = (await traced.stored())["nodes"]
    names = {ROOT: ROOT} | {id: node["name"] for id, node in nodes.items() if id != ROOT}
    traced.trace(op)
    made = set((await traced.stored())["nodes"]) - set(nodes)
    names |= dict.fromkeys(made, "new")
    assert {
        " ".join(names.get(part, part) for part in key[:3]) for key in traced.written
    } == records


@pytest.mark.parametrize("space", [0, 1], ids=["small", "large"])
def test_moving_a_cell_writes_as_much_whatever_is_below_it(small_and_large, space):
    space = small_and_large[space]
    space.trace(attach(N1, ROOT))
    alone = len(space.written)
    space.trace(attach(N9, ROOT))
    assert len(space.written) == alone
