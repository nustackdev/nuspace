"""What a Cell is called, what it is, and what is above it."""

from __future__ import annotations

import nu
import nustd.kv as kv
from nucell.cell import Cell, Cells
from nucell.store import ROOT
from nuspace.page import is_page

from .move import is_fixed


__all__ = ["follow_looks", "look", "on_row_change", "row", "trail"]


def _kind(cell: Cell) -> nu.Str:
    """What it is in a word: ``page``, ``block``, else the first other word of its class, ``folder`` or ``cell``."""

    def other(words: nu.Ref) -> nu.Nu:
        named = nu.List(words).iter().filter(lambda word: nu.Str(word) != "page")
        none = nu.If(cell.spec.is_null(), "folder", "cell")
        return nu.If(nu.List(words).contains("block"), "block", named.first(none))

    return nu.Str(nu.If(is_page(cell), "page", nu.let(other, words=cell.cls)))


def look(cell: Cell) -> dict[str, nu.Nu]:
    """How a Cell looks wherever it shows. One with no icon gets one in the browser, by its kind and its Spec."""
    return {
        "name": cell.name.fallback(""),
        "icon": cell.attributes.get_item("icon", ""),
        "kind": _kind(cell),
        "spec": cell.spec.fallback(""),
    }


def row(cell: Cell) -> nu.Dict:
    """What a list says of a Cell. ``inside`` is whether it has children, ``fixed`` whether it stays where it is."""
    return nu.Dict.of(**look(cell), inside=cell.first_child().exists(), fixed=is_fixed(cell))


def on_row_change(cell: Cell) -> nu.Nu:
    """Tells that :func:`row` may say something else."""
    return nu.OnAny(cell.on_change(), cell.on_content_change(), cell.on_children_change())


def trail(cell: Cell) -> nu.List:
    """The Cells above ``cell``, top first, without the root."""
    above = cell.ancestors().exclude(lambda one: one.id == ROOT)
    crumbs = above.map(lambda one: nu.Dict.of(id=one.id, **look(one)))
    return nu.List(crumbs.to_list()).reversed().to_list()


def follow_looks(cells: nu.ListArg[str], body: nu.Nu, *changes: nu.Nu) -> nu.Nu:
    """Run ``body`` now, and again when :func:`look` or :func:`trail` may say something else of one of ``cells``.

    So as it or one above it is changed or moved, and on each of ``changes`` too. As a move puts
    others above it, all is listened to anew after one. It never ends by itself.

    Args:
        cells: The ids of the Cells. One that there isn't is passed over.
        body: What reads them.
        changes: What else to listen to, opened anew with the rest.
    """
    there = Cells.of(cells)
    line = nu.List(kv.atomic(there.union(there.ancestors()).to_list()))

    def one(id: nu.Ref) -> nu.Nu:
        at = Cell.from_id(id)
        return nu.OnAny(at.on_change(), at.on_content_change(), at.on_entry_change())

    def listen(held: nu.Ref) -> nu.Nu:
        change = nu.OnAny(kv.atomic(nu.OnAnyEach(Cells.of(held).to_list(), one)), *changes)
        return nu.ReconcileWhile(change, line == held, body)

    return nu.ForeverDo(nu.let(listen, held=line))
