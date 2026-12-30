"""The Recipe ``web``: ``/web``, which ``ctl`` keeps running."""

from __future__ import annotations

import nu
import nustd.kv as kv
from nucell.cell import Cell, add
from nucell.recipe import Recipe
from nucell.store import ROOT
from nucell_std.sys.ctl import start, ticket

from .desks import add_favorites
from .server import WEB


__all__ = ["WEB_RECIPE"]


def _web() -> nu.Nu:
    web = Cell.from_path("/web")
    added = kv.atomic(
        nu.IfDo(
            web.exists().not_(),
            add(ROOT, "web", spec="nuspace.web", version=WEB.version) >> add(web, "tabs"),
        )
    )
    # Tickets and desks are in ``State`` and Cells in ``Store``, so it is a commit
    # of its own. One that has a ticket keeps it, so what was stopped stays so.
    asked = kv.atomic(
        nu.IfDo(ticket(web).exists().not_(), start(web, again="always")) >> add_favorites()
    )
    return nu.let(lambda _: nu.List.of(nu.Str(web)), _=added >> asked)


WEB_RECIPE = Recipe(
    "web",
    "The screen of a space, at /web. Adds it where it is missing, and keeps it running.",
    _web,
)
