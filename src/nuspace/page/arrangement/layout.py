"""``Layout``: Blocks in rows, one alone or some side by side, as somebody put them."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv as kv
from nucell.run import Here
from nucell_std.state import state
from nuspace.page.blocks import blocks, on_blocks_change
from nuspace.page.failing import logged

from .base import Arrangement
from .rows import Placed, Reordered, Shown


if TYPE_CHECKING:
    from nuspace.page.refs import PageRunRef


__all__ = ["Layout", "LayoutState"]


class LayoutState(nu.Shape):
    """What a Page with a :class:`Layout` keeps, in ``State``."""

    #: Its rows, see :mod:`.rows`. They may name Blocks that are gone, and miss
    #: some that somebody else added.
    rows = kv.PrimitiveListRef.slot()


def _rows() -> kv.PrimitiveListRef:
    return state(LayoutState, Here.cell).rows


class Layout(Arrangement):
    """Rows that the Page keeps. A Block that is in none, as a program added it, comes last."""

    @classmethod
    def reactions(cls, ref: PageRunRef) -> list[nu.Nu]:
        """Keeps the rows that the browser sends."""

        def reorder(asked: nu.Ref) -> nu.Nu:
            return logged(kv.atomic(_rows().set(Reordered(asked["rows"], blocks().to_list()))))

        return [nu.ReactEvery(ref.arrangement.on_reorder(), reorder)]

    @classmethod
    def show(cls, ref: PageRunRef) -> nu.Nu:
        """Sends the rows whole, and only when they are others."""
        rows = Shown(kv.atomic(_rows().fallback([])), blocks().to_list())
        change = nu.OnAny(on_blocks_change(), kv.atomic(_rows().on_change()))

        def send(now: nu.Ref, sent: nu.Ref) -> nu.Nu:
            return nu.IfDo(nu.Object(now) != sent, ref.arrangement.show_rows(now) >> sent.set(now))

        return nu.let(
            lambda sent: nu.Reconcile(change, nu.let(lambda now: send(now, sent), now=rows)),
            sent=None,
        )

    @classmethod
    def place(cls, new: nu.ListArg[str] = (), after: nu.StrArg | None = None) -> nu.Nu:
        """In one commit. ``new`` ones below a Block in a column go into that column."""
        placed = Placed(_rows().fallback([]), blocks().to_list(), new, after)
        return kv.atomic(_rows().set(placed))
