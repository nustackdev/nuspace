"""The kernel: a dispatcher plus a core library. It hosts top-level runs and records them.

The ops write what is wanted to ``Space.runs`` (``run.add``,
``interrupt_at``, ``kill_at``); the dispatcher hosts each run on a carrier
of the kernel's pool and writes what happened through the same ops. What
runs inside a run (which cells, where, how deep) is the prog's business,
written with the composition blocks below. An assembly runs the kernel as
one term, :func:`driver`, inside what it binds, after its :func:`init`
once per space::

    init()
      live indexes, /.init
    stores, the kernel's mp pool, bound()
      driver()
        reap, stamp opened_at, /.init, loop, finally close

The kernel names no file, path or process: the stores and the pool come
from the assembly. Reap and close end only what a kernel started; a run
asked for and never started stays pending, and the next kernel starts it.

The public composition API, what a plane's prog is written with:
:func:`cell_body` (the built-in wrap of every run and exec), :func:`load`
(a node's prog, rules applied), :func:`supervise` (one isolated arm per
live child), :func:`until_no_live_runs` (the end of a plane's run). Also
at the top: ``nuspace.cell_body`` and the rest.

- :mod:`.driver`: :func:`init` and :func:`driver`.
- :mod:`.kernel`: the dispatcher's loop, one arm per live run, and :func:`bound`.
- :mod:`.body`: :func:`cell_body` and :func:`load`.
- :mod:`.compose`: :func:`supervise`, :func:`until_no_live_runs`, placements.
- :mod:`.reap`: at start, what an earlier kernel started and left live, ended lost.
- :mod:`.close`: at a clean close, what this kernel started and left live, ended interrupted.
- :mod:`.live`: the live indexes' sets, made by :func:`init`.
- :mod:`.rules`: what to do with a class when a prog loads: :class:`Rules`, :func:`rule_list`.
- :mod:`.out`: a body's stdout and stderr, captured where it runs.
- :mod:`.records`: the guarded end writes the dispatcher, reap and close share.
- :mod:`.interactions`: the kernel's own nu interactions.
"""

from .body import FLUSH_SECONDS, cell_body, load
from .close import CLOSED, close
from .compose import in_process, own_process, supervise, until_no_live_runs
from .driver import driver, init
from .kernel import ORPHAN, POOL, UNENDED, bound
from .live import init_live
from .reap import LEFT_OVER, REAPERS, reap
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
    "in_process",
    "init",
    "init_live",
    "load",
    "own_process",
    "reap",
    "rule_list",
    "supervise",
    "until_no_live_runs",
]
