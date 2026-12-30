"""``Remove``: the browser removes Blocks, and takes that back, or moves one to another Page."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv as kv
from nucell.cell import Cell
from nucell.run import Here
from nuspace.page.blocks import blocks
from nuspace.page.failing import logged
from nuspace.page.is_page import is_page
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
            block, page = Cell.from_id(asked["block"]), Cell.from_id(asked["page"])
            may = nu.And(blocks().to_list().contains(block.id), page.id != Here.cell, is_page(page))
            # Out first, so its name is in the way of no other. It is in no row there, so it comes last.
            moved = kv.atomic(block.detach() >> put(nu.List.of(block.id), page.id))
            return logged(nu.IfDo(kv.atomic(may), moved))

        return [
            nu.ReactEvery(ref.membership.on_remove(), remove),
            nu.ReactEvery(ref.membership.on_restore(), restore),
            nu.ReactEvery(ref.membership.on_move(), move),
        ]
