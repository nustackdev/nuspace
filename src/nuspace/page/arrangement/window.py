"""``Window``: the part of a lazy List that is loaded, in one Run of its Page.

There are two ways it holds on to a part, by the kind of the List:

- **From the newest** (:func:`newest`), for one that follows its end or has the newest first. It goes
  from there as far as what was loaded goes, so what comes there pushes nothing out.
- **From the oldest** (:func:`oldest`), for any other: so many from the first one on, or around the
  Block it was opened at, so many above it and below.

More is loaded by making room: another number here.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.itertools as it
import nustd.kv as kv
from nucell.cell import Cell
from nuspace.page.blocks import blocks, is_block, on_blocks_change


if TYPE_CHECKING:
    from collections.abc import Collection, Sequence


__all__ = ["Window", "anchor", "around", "holding", "loaded", "loading", "most", "newest", "oldest"]


class Window(nu.Shape):
    """What is loaded, in a store that lives as long as the Run. So each window has its own."""

    #: The Blocks, in the order they show.
    ids = kv.PrimitiveListRef.slot()
    #: How many there are at least, when the Page has as many. From ``at`` on when there is one.
    size = kv.IntRef.slot()
    #: The Block it is around, ``""`` for the first ones.
    at = kv.StrRef.slot()
    #: How many there are above that one.
    above = kv.IntRef.slot()


def holding(order: Sequence[str], held: Collection[str], size: int, gap: int) -> list[str]:
    """How much of ``order`` is loaded: at least ``size``, and as far as those go that were (``held``).

    So what comes among them pushes none out. One that has more than ``gap`` others between it and
    the rest was moved away, and doesn't count.
    """
    reach, held = 0, set(held)
    for nr, id in enumerate(order):
        if id in held and (not reach or nr - reach <= gap):
            reach = nr + 1
    return list(order[: max(reach, size)])


def around(held: Sequence[str], at: str) -> list[str]:
    """``held`` without ``at``, the nearest to it first. When it isn't there, as they are."""
    if at not in held:
        return list(held)
    nr = held.index(at)
    return [held[to] for to in sorted(range(len(held)), key=lambda to: abs(to - nr)) if to != nr]


_Holding = nu.host(holding, name="Holding")
_Around = nu.host(around, name="Around")


def anchor() -> nu.Str:
    """:attr:`Window.at` now."""
    return nu.Str(kv.atomic(Window.at.fallback("")))


def most(*counts: nu.IntArg) -> nu.Int:
    """The biggest of them."""
    return nu.Int(nu.List.of(*counts).iter().max())


def newest(size: nu.IntArg, page: int, *, from_end: bool) -> nu.List:
    """The Blocks to be loaded, in the order they show. It reads those, and never the whole Page.

    Args:
        size: How many at least.
        page: How many come each time.
        from_end: The newest one is the last. Else it is the first.
    """

    def read(held: nu.Ref) -> nu.Nu:
        held = nu.List(held)
        any_left = held.iter().map(lambda id: is_block(Cell.from_id(id))).any()
        came = it.takewhile(lambda id: held.contains(id).not_(), blocks(reverse=from_end))
        fresh = nu.If(any_left, nu.Iterator(came).count(), 0)
        far = most(size, nu.Int(fresh) + held.len() + page)
        return _Holding(blocks(reverse=from_end).take(far).to_list(), held, size, page)

    ids = nu.List(nu.let(read, held=kv.atomic(Window.ids.fallback([]))))
    return nu.List(ids.reversed().to_list()) if from_end else ids


def oldest(size: nu.IntArg) -> nu.List:
    """The same for one that begins at its oldest, or around :attr:`Window.at`. What comes in between pushes some out."""

    def read(at: nu.Ref, above: nu.Ref) -> nu.Nu:
        up = blocks(after=at, reverse=True).take(nu.Int(above)).to_list()
        down = blocks(after=at).take(nu.Int(size) - 1).to_list()
        both = nu.List(up.reversed().to_list()) + nu.List.of(at) + nu.List(down)
        there = nu.If(is_block(Cell.from_id(at)), both, [])
        return nu.If(nu.Str(at) == "", blocks().take(size).to_list(), there)

    return nu.List(
        nu.let(
            read,
            at=anchor(),
            above=kv.atomic(Window.above.fallback(0)),
        )
    )


def _hold_on() -> nu.Nu:
    """The nearest Block that is loaded for :attr:`Window.at`, when that one is gone."""

    def choose(at: nu.Ref, held: nu.Ref) -> nu.Nu:
        held = nu.List(held)

        def to(next_one: nu.Ref) -> nu.Nu:
            nr = held.index(next_one)
            sizes = Window.above.set(nr) >> Window.size.set(held.len() - nr)
            return kv.atomic(Window.at.set(next_one) >> nu.IfDo(nu.Str(next_one) != "", sizes))

        there = nu.List(_Around(held, at)).iter()
        nearest = there.filter(lambda id: is_block(Cell.from_id(id))).first("")
        gone = nu.And(nu.Str(at) != "", nu.Not(is_block(Cell.from_id(at))))
        return nu.IfDo(gone, nu.let(to, next_one=nearest))

    return nu.let(choose, at=anchor(), held=kv.atomic(Window.ids.fallback([])))


def loading(now: nu.List) -> nu.Nu:
    """Keep :attr:`Window.ids` what one of the two says (``now``). It never ends by itself."""

    def write(ids: nu.Ref) -> nu.Nu:
        same = nu.And(Window.ids.exists(), nu.List(Window.ids.fallback([])) == nu.List(ids))
        return kv.atomic(nu.IfDo(nu.Not(same), Window.ids.set(ids)))

    sizes = (Window.size, Window.above, Window.at)
    change = nu.OnAny(on_blocks_change(), *(kv.atomic(one.on_change()) for one in sizes))
    return nu.Reconcile(change, _hold_on() >> nu.let(write, ids=now))


def loaded() -> tuple[nu.List, nu.Nu]:
    """The ids of the Blocks that are loaded, and what tells that they are others."""
    return nu.List(kv.atomic(Window.ids.fallback([]))), kv.atomic(Window.ids.on_change())
