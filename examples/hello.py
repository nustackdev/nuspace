"""Hello world: two cells that run at the same time, and one hears the other.

Run it::

    .venv/bin/python examples/hello.py
"""

import nu
import nustd.kv as kv
from nuspace.cell import Cell, add, set_attribute
from nuspace.run import Here, run
from nuspace.spec import Spec
from nuspace.store import ROOT, Space, init_space


me = Cell(Here.cell)


# Two Specs: functions that give a program.


def speaker(text: nu.StrArg) -> nu.Nu:
    return nu.Delay(0.5) >> set_attribute(me, "says", text)


def listener(to: nu.StrArg) -> nu.Nu:
    other = me.at(to)
    heard = nu.WaitUntil(other.on_change(), other.matches("[says]"))
    return heard >> nu.print(me.name, "hears", other.name, "say:", other.attributes["says"])


SPECS = (Spec("speaker", "0.1.0", speaker), Spec("listener", "0.1.0", listener))


# Two cells in a space, run in parallel.

ALICE = 'args = {"text": "hello world"}'
BOB = 'args = {"to": "../alice"}'

program = (
    init_space()
    >> add(ROOT, "alice", spec="hello.speaker", version="0.1.0", args=ALICE)
    >> add(ROOT, "bob", spec="hello.listener", version="0.1.0", args=BOB)
    >> nu.ParallelAsync(run(Cell.from_path("/alice")), run(Cell.from_path("/bob")))
)

if __name__ == "__main__":
    nu.run_in_loop(nu.With(kv.memory_navigator(tags=(Space,)), body=program))
