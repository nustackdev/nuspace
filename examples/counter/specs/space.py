"""A Block of your own: a number, and a button that adds one to it.

Run it from the root of the repo, add a page, and pick Counter with ``/``::

    nuspace run examples/counter

Every window shows the same number, and it is still there after a restart.
"""

from __future__ import annotations

import nu
import nustd.kv as kv
import nustd.ui as ui
from nucell.recipe import Recipe
from nucell.spec import Spec
from nucell_std.state import state
from nuspace.page import made


class Kept(nu.Shape):
    """What a counter keeps."""

    count = kv.IntRef.slot()


class Line(ui.Row):
    """What it draws, side by side."""

    count = ui.TextRef.slot()
    add = ui.ButtonRef.slot(label="Add one", size="sm")


class View(nu.Shape):
    """Its place on the page."""

    line = Line.slot(gap=3, align="center")


def counter() -> nu.Nu:
    """The program of the Block. It runs for as long as a page with it is open."""
    count, line = state(Kept).count, View.line
    now = kv.atomic(count.fallback(0))
    return ui.boot(line) >> nu.ParallelAsync(
        # Once at the start, and then each time it changes, whoever changed it.
        nu.Reconcile(kv.atomic(count.on_change()), line.count.set(nu.str(now))),
        nu.ReactEvery(line.add.on_click(), lambda _: kv.atomic(count.set(count.fallback(0) + 1))),
    )


COUNTER = Spec("counter", "0.1.0", counter)


def new_counter(start: nu.IntArg = 0) -> nu.Nu:
    """Make one, ready to use."""
    return made(
        "counter",
        cls=["block"],
        spec="space.counter",
        version=COUNTER.version,
        keep=lambda id: kv.atomic(state(Kept, id).count.set(start)),
    )


SPECS = (COUNTER,)

RECIPES = (
    Recipe(
        "counter",
        "A number, and a button that adds one to it.",
        new_counter,
        {"title": "Counter", "icon": "lucide:hash"},
        tags=("block",),
    ),
)
