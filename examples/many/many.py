"""Many cells at once: a wave that goes through all of them.

Every cell waits for the one before it to light up, then lights up itself.
All of them run at the same time from the start.

    .venv/bin/python examples/many/many.py 200
"""

from __future__ import annotations

import sys
import time

import nu
import nustd.kv as kv
from nuspace.cell import Cell, add, set_attribute
from nuspace.run import Here, run
from nuspace.spec import Spec
from nuspace.store import ROOT, Space, init_space


me = Cell(Here.cell)


def light(after: nu.StrArg | None = None) -> nu.Nu:
    """Light up, once the cell ``after`` has."""
    lit = set_attribute(me, "lit", True)
    if after is None:
        return nu.Delay(0.5) >> lit
    before = me.at(after)
    return nu.WaitUntil(before.on_change(), before.matches("[lit]")) >> lit


SPECS = (Spec("light", "0.1.0", light),)


def cell(n: int) -> nu.Nu:
    args = f"args = {{'after': '../c{n - 1}'}}" if n else ""
    return add(ROOT, f"c{n}", spec="many.light", version="0.1.0", args=args)


def main(count: int) -> None:
    root, began = Cell(ROOT), time.perf_counter()

    def said(text: str) -> nu.Nu:
        clock = nu.host(lambda: f"{time.perf_counter() - began:5.2f}s", name="Clock")
        return nu.print(clock(), text)

    def lit() -> nu.Nu:
        return root.select("[lit]").count()

    watch = nu.ForeverDo(nu.Delay(0.25) >> nu.print("      ", lit(), "of", count, "are lit"))
    wave = nu.ForEachParAsync(root.children().to_list(), lambda id: run(id))
    program = (
        init_space()
        >> kv.atomic(nu.Sequential(*(cell(n) for n in range(count))))
        >> said(f"{count} cells added, running all of them")
        >> nu.Race(wave, watch)
        >> said("all have run")
        >> nu.print("      ", lit(), "of", count, "are lit")
    )
    nu.run_in_loop(nu.With(kv.memory_navigator(tags=(Space,)), body=program))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 200)
