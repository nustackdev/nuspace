"""The kernel: a dispatcher plus a core library. It hosts top-level Runs and records them.

What it does: seed ``/`` and ``/.init`` once per space; reap what a crashed
kernel left live; boot ``/.init``; dispatch one arm per live top-level Run
(its own carrier, its attempts hosted and restarted in place, the kill
deadline watched, removals, moves); wrap every attempt of every Run in the
body (``Here``, selectors, output, the one watch, end); close what is live
at stop.

The ops write what is wanted to ``Space.tickets`` and ``Space.runs``
(``run.add``, ``restart``, ``stop``, ``kill_at``); the dispatcher hosts
each top-level Run on a carrier of the kernel's pool and writes what
happened through the same ops. What runs inside a Run (which cells, where,
how deep) is the prog's business: each child is its own Run, the prog its
manager, written with nuverse's core progs, or any prog over :func:`cell_body`.
An assembly runs the kernel as one term, :func:`driver`, inside what it
binds, after its :func:`seed` once per space::

    seed()
      live indexes, /.init
    stores, the kernel's mp pool, bound()
      driver()
        backfill, reap, stamp opened_at, /.init, loop, finally close

The kernel names no file, path or process: the stores and the pool come
from the assembly. Reap and close end only what a kernel started; a Run
pending (never started, or mid restart) stays, and the next kernel starts it.

The kernel contract a plane's prog builds on: :func:`cell_body` (the
built-in wrap of every attempt, where ``Here`` is bound), :func:`load` (a
node's prog, its selectors applied), the Run ops (``nuspace.run``:
``ensure_child`` for a child's Run, ``start``, ``settle``, the controls)
and :func:`lost_text` (why a carrier lost its body). Also at the top:
``nuspace.cell_body``, ``nuspace.load``. How a plane composes its children
(which run, where, when it is over) is policy: nuverse's progs.

- :mod:`.driver`: :func:`seed` and :func:`driver`.
- :mod:`.dispatch`: the dispatcher's loop, one arm per live top-level Run, and :func:`bound`.
- :mod:`.body`: :func:`cell_body` and :func:`load`, each body's output caught by ``nustd.capture``.
- :mod:`.records`: the guarded end of a Run and what is live below it, the live sets
  (:func:`seed_live`), error text.
- :mod:`.reap`: at start, what an earlier kernel started and left live, ended lost.
- :mod:`.close`: at a clean close, what this kernel started and left live, ended interrupted.
- :mod:`.init`: ``/.init``, the plane the kernel seeds and boots, and the
  system planes installed through it. Namespaced: ``nuspace.kernel.init.boot(...)``.
"""

from . import init
from .body import FLUSH_SECONDS, cell_body, load
from .close import CLOSED, close
from .dispatch import POOL, UNENDED, bound, lost_text
from .driver import driver, seed
from .reap import LEFT_OVER, REAPERS, reap
from .records import seed_live


__all__ = [
    "CLOSED",
    "FLUSH_SECONDS",
    "LEFT_OVER",
    "POOL",
    "REAPERS",
    "UNENDED",
    "bound",
    "cell_body",
    "close",
    "driver",
    "init",
    "load",
    "lost_text",
    "reap",
    "seed",
    "seed_live",
]
