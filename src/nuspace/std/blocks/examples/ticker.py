"""A count that goes up by one a second."""

from __future__ import annotations

import nu
import nustd.kv as kv
import nustd.ui as ui
from nucell.recipe import Recipe
from nucell.spec import Spec
from nucell_std.state import state
from nuspace.page import made


__all__ = ["TICKER", "TICKER_RECIPE", "Tick"]


class Tick(nu.Shape):
    """What it keeps."""

    #: The seconds so far.
    n = kv.IntRef.slot()


def ticker() -> nu.Nu:
    """Counts for as long as its page is open, in each window on its own."""
    n, tile = state(Tick).n, ui.StatRef("seconds")
    now = kv.atomic(n.fallback(0))
    return tile.set_label("Seconds this page was open") >> nu.ParallelAsync(
        nu.ForeverDo(nu.DelayedDo(1.0, kv.atomic(n.set(n.fallback(0) + 1)))),
        nu.Reconcile(kv.atomic(n.on_change()), tile.set_value(nu.str(now))),
    )


def _ticker(start: nu.IntArg = 0) -> nu.Nu:
    return made(
        "ticker",
        cls=["block"],
        spec="nuspace.ticker",
        version=TICKER.version,
        keep=lambda id: kv.atomic(state(Tick, id).n.set(start)),
    )


TICKER = Spec("ticker", "0.1.0", ticker)

TICKER_RECIPE = Recipe(
    "ticker",
    "A stat tile counting the seconds its page was open.",
    _ticker,
    {"title": "Ticker", "icon": "lucide:timer", "group": "tools", "is_block": True},
)
