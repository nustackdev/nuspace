"""The plane progs the web device's planes run with, until they move to nuverse with them (V3).

nuspace ships no core progs: these are the two the web planes need, the
same composition nuverse's ``core.inproc-async`` and ``core.mp`` use.

- :data:`ASYNC`: one process, every cell an async task in it. Home,
  settings, search's role plane, the indexer and the pruner.
- :data:`MP`: each cell in its own process. A search plane (its cell may
  block on a slow match).
- :data:`NOOP`: runs nothing. The searches folder: each search runs alone.
"""

from __future__ import annotations

from nuspace.shapes.node import NOOP
from nuspace.system.init import PROG as ASYNC


__all__ = ["ASYNC", "MP", "NOOP"]


MP = """\
import nu
import nuspace
from nuspace.kernel import own_process


def out():
    return nu.Race(nuspace.supervise(own_process), nuspace.until_no_live_runs())
"""
