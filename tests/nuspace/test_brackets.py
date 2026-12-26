"""The brackets: ``nuspace.atomic`` and ``nuspace.bracketed``."""

from __future__ import annotations

import pytest
from _support import fixed

import nu
import nuspace
import nustd.kv
from nuspace.kernel.here import inside
from nuspace.shapes import Space


STORES = ("memory", "sqlite")


class Counter(nu.Shape):
    value = nustd.kv.IntRef.slot()


def test_atomic_is_the_kv_bracket():
    assert nuspace.atomic is nustd.kv.atomic


async def test_atomic_refuses_a_term_writing_two_stores(store):
    both = nuspace.atomic(
        fixed.plane("root", "s", id="p", name="p")
        >> nuspace.Cell.from_path("/").state(Counter).value.set(1)
    )
    with pytest.raises(nustd.kv.BracketError):
        await store.run(both)


async def test_bracketed_brackets_each_step_on_its_store(store):
    """A flow writing Space then State: one commit each, the State write reading Space."""
    await store.run(
        nuspace.atomic(
            fixed.plane("root", "s", id="p", name="p") >> fixed.cell("p", "s", id="c1", name="c1")
        )
    )
    mine = nuspace.Cell.from_entry(nuspace.Here.cell).state(Counter).value
    named = Space.entries["p"].children["c1"].name
    term = nuspace.cell.rename(nuspace.Cell.from_id("c1"), "Named") >> mine.set(nu.Len(named))
    await store.run(inside(nuspace.bracketed(term), cell=nuspace.Cell.from_id("c1")))
    assert await store.read(nuspace.Cell.from_id("c1").state(Counter).value) == 5
    assert await store.read(named) == "Named"


def test_bracketed_keeps_a_bracket_already_there_and_brackets_a_loop_per_step():
    op = nuspace.atomic(nuspace.cell.rename(nuspace.Cell.from_id("p"), "x"))
    assert nuspace.bracketed(op) is op
    loop = nu.ForeverDo(nu.DelayedDo(1.0, nuspace.Cell.from_path("/").state(Counter).value.set(1)))
    assert isinstance(nuspace.bracketed(loop), nu.ForeverDo)
