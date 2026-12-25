"""Runs: every run of a cell is written down, with what it started and how it ended.

``/report`` runs ``/report/fetch`` twice and ``/report/send``, which fails.
Afterwards the tree of runs is printed.

    .venv/bin/python examples/runs.py
"""

from __future__ import annotations

import nu
import nustd.kv as kv
from nuspace.cell import Cell, add
from nuspace.run import Here, Run, run, runs_of
from nuspace.spec import Spec
from nuspace.store import Space, init_space


root, report, me = Cell.from_path("/"), Cell.from_path("/report"), Cell(Here.cell)


# --- the Specs ---


def everything() -> nu.Nu:
    """Fetch twice, then send, and go on when that fails."""
    fetch, send = run(me.at("fetch")), run(me.at("send"))
    return fetch >> fetch >> nu.TryCatch(send, catch=lambda error: nu.print("not sent:", error))


def fetch() -> nu.Nu:
    return nu.print("fetching, as the run", Here.run)


def send(to: nu.StrArg) -> nu.Nu:
    return nu.Raise(nu.Str("nobody is called ") + to)


SPECS = tuple(Spec(body.__name__, "0.1.0", body) for body in (everything, fetch, send))


# --- the tree of runs ---


def line(id: nu.Ref, indent: str = "") -> nu.Nu:
    """One run: its cell, how it ended and why."""
    it = Run(id)
    return nu.print(indent + it.cell.name, it.exit, it.error.fallback(""))


def with_children(id: nu.Ref) -> nu.Nu:
    """One run, and below it the ones its program started."""
    children = Run(id).children().to_list()
    return line(id) >> nu.ForEachDo(children, lambda child: line(child, indent="    "))


program = (
    init_space()
    >> add(root, "report", spec="reports.everything", version="0.1.0")
    >> add(report, "fetch", spec="reports.fetch", version="0.1.0")
    >> add(report, "send", spec="reports.send", version="0.1.0", args='args = {"to": "bob"}')
    >> run(report)
    >> nu.ForEachDo(runs_of(report).to_list(), with_children)
)

if __name__ == "__main__":
    nu.run(nu.With(kv.memory_navigator(tags=(Space,)), body=program))
