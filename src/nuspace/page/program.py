"""The Spec ``page``: runs the Blocks of a Page, says how they sit, and hears what is asked of it."""

from __future__ import annotations

import nu
import nustd.kv as kv
from nucell.cell import Cell, Cells
from nucell.combiners import children_by_class
from nucell.recipe import use
from nucell.run import Here
from nucell.spec import Spec
from nucell_std.orchestration import restart_child, supervise
from nucell_std.state import state

from .follow import follow
from .logged import logged
from .recipe import put
from .refs import here
from .shapes import PageState


__all__ = ["PAGE", "page"]


@nu.host
def _Rows(order: list[str], blocks: list[str]) -> list[dict[str, str]]:  # noqa: N802
    """A row for each Block: in this order, and then those it misses."""
    there, placed = set(blocks), set(order)
    shown = [id for id in order if id in there] + [id for id in blocks if id not in placed]
    return [{"kind": "block", "block": id} for id in shown]


@nu.host
def _Placed(  # noqa: N802
    order: list[str], blocks: list[str], new: list[str] = (), after: str | None = None
) -> list[str]:
    """The whole order, with ``new`` below ``after``, at the top for ``None``, and last when that isn't there."""
    placed = set(order)
    whole = [*order, *(id for id in blocks if id not in placed)]
    at = 0 if after is None else whole.index(after) + 1 if after in whole else len(whole)
    return [*whole[:at], *new, *whole[at:]]


def page() -> nu.Nu:
    """The program of a Page. Its Blocks are its children with the class ``block``.

    One that fails stays down until it is asked to run again. It never ends by
    itself.
    """
    me, drawn = Cell.from_id(Here.cell), here()
    order = state(PageState).order
    held = children_by_class(me, ["block"])
    blocks = held.to_list()
    # Also when a child becomes a Block or stops being one, which its parent isn't told of.
    change = nu.OnAny(me.on_children_change(), Cells.on_by_class_change("block"))
    show = drawn.arrangement.show_rows(_Rows(kv.atomic(order.fallback([])), blocks))

    def add(asked: nu.Ref) -> nu.Nu:
        def place(ids: nu.Ref) -> nu.Nu:
            # Its place first, so it never shows at the end before it is there.
            placed = _Placed(order.fallback([]), blocks, ids, asked["after"])
            answer = drawn.membership.added(asked["token"], block=nu.List(ids).first_elem())
            return kv.atomic(order.set(placed)) >> put(ids, Here.cell) >> show >> answer

        return nu.TryCatch(
            nu.let(place, ids=use(asked["recipe"])),
            catch=lambda error: drawn.membership.added(asked["token"], error=nu.str(error)),
        )

    def remove(asked: nu.Ref) -> nu.Nu:
        gone = held.filter(lambda block: nu.List(asked["blocks"]).contains(block))
        # The order keeps their places, for those that come back.
        return logged(kv.atomic(order.set(_Placed(order.fallback([]), blocks))) >> gone.detach())

    def restore(asked: nu.Ref) -> nu.Nu:
        gone = nu.List(asked["blocks"]).iter().filter(lambda id: Cell.from_id(id).is_top())
        return logged(put(gone.to_list(), Here.cell))

    def restart(asked: nu.Ref) -> nu.Nu:
        return logged(restart_child(asked["block"]))

    return nu.ParallelAsync(
        supervise(cells=blocks, change=change, again="never"),
        follow(blocks, change, lambda run: drawn[run], props=lambda cell: {"cls": cell.cls}),
        nu.Reconcile(nu.OnAny(change, kv.atomic(order.on_change())), show),
        nu.ReactEvery(drawn.membership.on_add(), add),
        nu.ReactEvery(drawn.membership.on_remove(), remove),
        nu.ReactEvery(drawn.membership.on_restore(), restore),
        nu.ReactEvery(drawn.on_block_restart(), restart),
    )


PAGE = Spec("page", "0.1.0", page)
