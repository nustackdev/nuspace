"""``Layout``: Blocks in rows, one alone or some side by side, as somebody put them."""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

import nu
import nustd.kv as kv
from nucell.cell import Cell, Cells
from nucell.run import Here
from nucell_std.state import state
from nuspace.page.blocks import blocks, is_block
from nuspace.page.failing import logged
from nuspace.page.recipe import put

from .base import Arrangement
from .ref import LAYOUT
from .rows import Held, Placed, Reflowed, Shown, Without


if TYPE_CHECKING:
    from nuspace.page.refs import PageRunRef


__all__ = ["Layout", "LayoutState", "reflow"]


class LayoutState(nu.Shape):
    """What a Page with a :class:`Layout` keeps, in ``State``."""

    #: Its rows, see :mod:`.rows`. They may name Blocks that are gone, and miss
    #: some that somebody else added.
    rows = kv.PrimitiveListRef.slot()


class _Flowing(nu.Shape):
    """How :func:`reflow` lays out, in a store that lives as long as the Run, as each window has its own width."""

    #: The width, and the steps.
    flow = kv.PrimitiveTupleRef.slot()


def _rows() -> kv.PrimitiveListRef:
    return state(LayoutState, Here.cell).rows


class Layout(Arrangement):
    """Rows that the Page keeps. A Block that is in none, as a program added it, comes last."""

    kind: ClassVar[str] = LAYOUT

    @classmethod
    def around(cls, program: nu.Nu, *, window: bool) -> nu.Nu:
        """The store of :func:`reflow`."""
        return nu.With(kv.memory_navigator(tags=(_Flowing,)), body=program) if window else program

    @classmethod
    def reactions(cls, ref: PageRunRef) -> list[nu.Nu]:
        """Keeps no place for a Block that is in another Cell now."""

        def forget(child: nu.Ref) -> nu.Nu:
            def write(now: nu.Ref) -> nu.Nu:
                # One that was removed is in no Cell, and may come back.
                into = Cell.from_id(child).parent().fallback(Here.cell)
                left = nu.List(Without(now, nu.List.of(child)))
                gone = nu.And(into != Here.cell, left != nu.List(now))
                return nu.IfDo(gone, _rows().set(left))

            return logged(kv.atomic(nu.let(write, now=_rows().fallback([]))))

        return [nu.ReactEvery(Cell.from_id(Here.cell).on_children_change(), forget)]

    @classmethod
    def show(cls, ref: PageRunRef) -> nu.Nu:
        """Sends the rows whole, and only when they are others."""
        ids, others = cls.shown()
        rows = Shown(kv.atomic(_rows().fallback([])), ids)
        flow = kv.atomic(_Flowing.flow.fallback(()))
        change = nu.OnAny(
            others, kv.atomic(_rows().on_change()), kv.atomic(_Flowing.flow.on_change())
        )

        def laid(flow: nu.Ref) -> nu.Nu:
            by_width = Reflowed(rows, nu.Tuple(flow)[0], nu.Tuple(flow)[1])
            return nu.If(nu.Tuple(flow).len() == 0, rows, by_width)

        def send(now: nu.Ref, sent: nu.Ref) -> nu.Nu:
            return nu.IfDo(nu.Object(now) != sent, ref.arrangement.show_rows(now) >> sent.set(now))

        now = nu.let(laid, flow=flow)
        return nu.let(
            lambda sent: nu.Reconcile(change, nu.let(lambda now: send(now, sent), now=now)),
            sent=None,
        )

    @classmethod
    def put(
        cls,
        ids: nu.ListArg[str],
        at: nu.DictArg[str, object],
        ensure: nu.Nu = nu.Noop(),  # noqa: B008
    ) -> nu.Nu:
        """Those after a Block in a column go into that column. ``at`` is what :func:`~.rows.placed` takes."""
        placed = Placed(_rows().fallback([]), blocks().to_list(), ids, at)
        come = Cells.of(nu.List(ids)).exclude(is_block).to_list()
        # Two stores, so two commits. Rows that name what isn't there yet show nothing of it. It is
        # looked at before, so that no place is written for one that doesn't come, and as it comes.
        kept = kv.atomic(ensure) >> kv.atomic(_rows().set(placed))
        return kept >> kv.atomic(ensure >> put(come, Here.cell))

    @classmethod
    def remove(cls, ids: nu.ListArg[str]) -> nu.Nu:
        """Their places stay in the rows, which are written down for all, as some may be in none."""
        placed = Placed(_rows().fallback([]), blocks().to_list())
        return kv.atomic(_rows().set(placed)) >> super().remove(ids)

    @classmethod
    def restore(
        cls,
        ids: nu.ListArg[str],
        at: nu.DictArg[str, object],
        ensure: nu.Nu = nu.Noop(),  # noqa: B008
    ) -> nu.Nu:
        """The rows have their places. Those that have none any more go where the window had them."""

        def back(rows: nu.Ref) -> nu.Nu:
            lost = nu.List(ids).iter().filter(lambda id: nu.List(Held(rows)).contains(id).not_())
            placed = Placed(rows, blocks().to_list(), lost.to_list(), at)
            return kv.atomic(_rows().set(placed))

        kept = nu.let(back, rows=kv.atomic(_rows().fallback([])))
        return kv.atomic(ensure) >> kept >> kv.atomic(ensure >> put(ids, Here.cell))


def reflow(ref: PageRunRef, columns: tuple[tuple[int, int], ...]) -> nu.Nu:
    """Lay the Blocks of a :class:`Layout` out by how wide the Page is, for the ``reactions`` of a kind.

    ::

        from nuspace.page import Page, arrangement, viewport

        class Stats(Page, arrangement.Layout, viewport.Screen):
            @classmethod
            def reactions(cls, ref):
                return [arrangement.reflow(ref, ((0, 1), (720, 3)))]

    One Block to a row, and three from 720 pixels on. Each window has its own width, so this is
    done as the rows go out to it, and what the Page keeps is their order. Dragging one changes that
    order and not the grid. It never ends by itself.

    Args:
        ref: Its place in the window.
        columns: From which width on how many are side by side, see :func:`~.rows.reflowed`.
    """
    steps = tuple(tuple(step) for step in columns)
    return nu.ReactEvery(
        ref.viewport.on_resized(),
        lambda said: kv.atomic(_Flowing.flow.set(nu.Tuple.of(said["w"], steps))),
    )
