"""``Add``: the browser adds Blocks."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
from nucell.recipe import use
from nucell.run import Here
from nuspace.page.recipe import put


if TYPE_CHECKING:
    from nuspace.page.arrangement import Arrangement
    from nuspace.page.refs import PageRunRef


__all__ = ["Add"]


class Add:
    """New Blocks, each from a Recipe, below the one it was asked for at."""

    @classmethod
    def props(cls) -> dict[str, object]:
        """Has the browser offer it."""
        return {"membership.add.enabled": True}

    @classmethod
    def reactions(cls: type[Arrangement], ref: PageRunRef) -> list[nu.Nu]:
        """Does what is asked, and answers each with the new Block or why there is none."""

        def add(asked: nu.Ref) -> nu.Nu:
            def to_page(ids: nu.Ref) -> nu.Nu:
                # Its place first, so it never shows at the end before it is there.
                placed = cls.place(ids, asked["after"])
                # And who asked knows it before it shows, to keep the text that waits for it in sight.
                answer = ref.membership.added(asked["token"], block=nu.List(ids).first_elem())
                return placed >> answer >> put(ids, Here.cell)

            return nu.TryCatch(
                nu.let(to_page, ids=use(asked["recipe"])),
                catch=lambda error: ref.membership.added(asked["token"], error=nu.str(error)),
            )

        return [nu.ReactEvery(ref.membership.on_add(), add)]
