"""A space that changes itself: a plane that runs its cells, and a cell that adds more of them.

``/home`` runs its children and follows them. ``clock`` ticks into an attribute
of its own, ``watcher`` prints when it does, ``maker`` adds a second watcher,
renames it and takes it out, and ``broken`` has a typo in its args.

Run it, it ends by itself after a few seconds::

    .venv/bin/python examples/run.py

The Specs are found as in any installed package, see ``specs.py``. They say
``me`` and never where their cell is.
"""

from __future__ import annotations

import asyncio

import nu
import nustd.kv as kv
from nuspace.cell import Cell, add, detach, edit, set_attribute
from nuspace.run import Here, run
from nuspace.spec import Spec
from nuspace.store import ROOT, Space, init_space


#: The cell whose program is running.
me = Cell(Here.cell)


# --- the Specs ---


def follow() -> nu.Nu:
    """Run the children of this cell, each until it ends or is no child any more."""

    def child(id: nu.Ref) -> nu.Nu:
        name = Cell(id).name
        return nu.TryCatch(
            nu.print("  +", name, "starts") >> run(id),
            catch=lambda error: nu.print("  !", error),
            finally_=nu.print("  -", name, "ends"),
        )

    return nu.ReconcileLatestEach(me.children().to_list(), me.on_children_change(), child)


def clock(every: nu.FloatArg = 0.5) -> nu.Nu:
    """Count up the attribute ``ticks`` of this cell."""
    ticks = nu.Int(me.attributes.get_item("ticks", 0))
    return nu.ForeverDo(nu.Delay(every) >> set_attribute(me, "ticks", ticks + 1))


def watcher(source: nu.StrArg) -> nu.Nu:
    """Print the ticks of the cell at ``source`` whenever that changes."""
    seen = me.at(source)
    said = nu.print("   ", me.name, "sees", seen.attributes.get_item("ticks", 0))
    # Taken out of its plane, this cell has no neighbours any more.
    return nu.ReactEvery(seen.on_change(), kv.atomic(nu.IfDo(seen.exists(), said)))


def maker(source: nu.StrArg, wait: nu.FloatArg = 1.0) -> nu.Nu:
    """Add a cell with the content of the one at ``source``, rename it, and take it out again."""
    pause, like, plane = nu.Delay(wait), me.at(source), me.at("..")
    return (
        pause
        >> nu.print("maker: add second")
        >> add(plane, "second", spec=like.spec, version=like.version, args=like.args)
        >> pause
        >> nu.print("maker: call it renamed")
        >> edit(plane.at("second"), name="renamed")
        >> pause
        >> nu.print("maker: detach it")
        >> detach(plane.at("renamed"))
    )


SPECS = tuple(Spec(body.__name__, "0.1.0", body) for body in (follow, clock, watcher, maker))


# --- the space ---


BROKEN = """\
args = {
    "every": fast,
}
"""


def main() -> None:
    root, home = Cell(ROOT), Cell.from_path("/home")

    def cell(name: str, spec: str, args: str = "") -> nu.Nu:
        return add(home, name, spec=f"living.{spec}", version="0.1.0", args=args)

    program = (
        init_space()
        >> add(root, "home", spec="living.follow", version="0.1.0")
        >> cell("clock", "clock")
        >> cell("watcher", "watcher", 'args = {"source": "../clock"}')
        >> cell("maker", "maker", 'args = {"source": "../watcher"}')
        >> cell("broken", "clock", BROKEN)
        >> nu.Timeout(4.2, run(home), on_timeout=nu.print("time is up"))
        >> nu.print("left in /home:", home.children().map(lambda id: Cell(id).name).to_list())
    )
    asyncio.run(nu.arun(nu.With(kv.memory_navigator(tags=(Space,)), body=program)))


if __name__ == "__main__":
    main()
