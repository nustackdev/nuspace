"""``Remove``: the browser removes Blocks, and takes that back, or moves one into another Cell."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv as kv
from nucell.cell import Cell
from nucell.run import Here
from nuspace.page.blocks import blocks
from nuspace.page.failing import logged
from nuspace.page.recipe import put


if TYPE_CHECKING:
    from nuspace.page.arrangement import Arrangement
    from nuspace.page.refs import PageRunRef


__all__ = ["Remove"]


class Remove:
    """Blocks are taken out of the space, with all they keep, so they can come back where they were."""

    @classmethod
    def props(cls) -> dict[str, object]:
        """Has the browser offer it."""
        return {"membership.remove.enabled": True}

    @classmethod
    def reactions(cls: type[Arrangement], ref: PageRunRef) -> list[nu.Nu]:
        """Does what is asked. What isn't there, or never went, is left alone."""

        def remove(asked: nu.Ref) -> nu.Nu:
            gone = blocks().filter(lambda block: nu.List(asked["blocks"]).contains(block))
            # Places are kept only of those that have one, so all get theirs now.
            return logged(cls.place() >> gone.detach())

        def restore(asked: nu.Ref) -> nu.Nu:
            gone = nu.List(asked["blocks"]).iter().filter(lambda id: Cell.from_id(id).is_top())
            return logged(put(gone.to_list(), Here.cell))

        def move(asked: nu.Ref) -> nu.Nu:
            block, into = Cell.from_id(asked["block"]), Cell.from_id(asked["into"])
            there = into.path().is_null().not_()
            may = nu.And(blocks().to_list().contains(block.id), into.id != Here.cell, there)
            # On another Page it is in no row, so it comes last.
            return logged(nu.IfDo(kv.atomic(may), put(nu.List.of(block.id), into.id)))

        return [
            nu.ReactEvery(ref.membership.on_remove(), remove),
            nu.ReactEvery(ref.membership.on_restore(), restore),
            nu.ReactEvery(ref.membership.on_move(), move),
        ]
