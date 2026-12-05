"""The kernel: a dispatcher plus a core library. It hosts top-level runs and records them.

What it does: seed ``/`` and ``/.init`` once per space; reap what a crashed
kernel left live; boot ``/.init``; dispatch one arm per live run (its own
carrier, the body hosted, the kill deadline watched, removals, moves); wrap
every run and exec in the body (``Here``, rules, output, interrupt, end);
close what is live at stop.

The ops write what is wanted to ``Space.runs`` (``run.add``,
``interrupt_at``, ``kill_at``); the dispatcher hosts each run on a carrier
of the kernel's pool and writes what happened through the same ops. What
runs inside a run (which cells, where, how deep) is the prog's business,
written with nuverse's core progs, or any prog over :func:`cell_body`.
An assembly runs the kernel as one term, :func:`driver`, inside what it
binds, after its :func:`seed` once per space::

    seed()
      live indexes, /.init
    stores, the kernel's mp pool, bound()
      driver()
        reap, stamp opened_at, /.init, loop, finally close

The kernel names no file, path or process: the stores and the pool come
from the assembly. Reap and close end only what a kernel started; a run
asked for and never started stays pending, and the next kernel starts it.

The kernel contract a plane's prog builds on: :func:`cell_body` (the
built-in wrap of every run and exec, where ``Here`` is bound),
:func:`load` (a node's prog, rules applied), the exec sheet's ops (``nuspace.execs``,
:func:`~nuspace.ops.execs.key_below` for a child's key) and
:func:`lost_text` (why a carrier lost its body). Also at the top:
``nuspace.cell_body``, ``nuspace.load``. How a plane composes its children
(which run, where, when it is over) is policy: nuverse's progs.

- :mod:`.driver`: :func:`seed` and :func:`driver`.
- :mod:`.dispatch`: the dispatcher's loop, one arm per live run, and :func:`bound`.
- :mod:`.body`: :func:`cell_body` and :func:`load`.
- :mod:`.out`: a body's stdout and stderr, captured where it runs.
- :mod:`.records`: the guarded end writes, the live sets (:func:`seed_live`), error text.
- :mod:`.reap`: at start, what an earlier kernel started and left live, ended lost.
- :mod:`.close`: at a clean close, what this kernel started and left live, ended interrupted.
- :mod:`.rules`: what to do with a class when a prog loads: :class:`Rules`, :func:`rule_list`.
- :mod:`.init`: ``/.init``, the plane the kernel seeds and boots, and the
  system planes installed through it. Namespaced: ``nuspace.kernel.init.boot(...)``.
"""

from . import init
from .body import FLUSH_SECONDS, cell_body, load
from .close import CLOSED, close
from .dispatch import ORPHAN, POOL, UNENDED, bound, lost_text
from .driver import driver, seed
from .reap import LEFT_OVER, REAPERS, reap
from .records import seed_live
from .rules import Rule, Rules, class_of, rule_list


__all__ = [
    "CLOSED",
    "FLUSH_SECONDS",
    "LEFT_OVER",
    "ORPHAN",
    "POOL",
    "REAPERS",
    "UNENDED",
    "Rule",
    "Rules",
    "bound",
    "cell_body",
    "class_of",
    "close",
    "driver",
    "init",
    "load",
    "lost_text",
    "reap",
    "rule_list",
    "seed",
    "seed_live",
]
