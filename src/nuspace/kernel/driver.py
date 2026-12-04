"""The kernel's two terms: :func:`init`, once per space, and :func:`driver`, its whole life at every start.

:func:`init` makes what the kernel needs in the stores and keeps there: the
live indexes and ``/.init``, the one plane it seeds (root is core's). An
assembly runs it when it inits a space, after core's init
(``nuspace.shapes.stores.init``). :func:`driver`, from reap to close::

    reap                 what an earlier kernel started and left live, ended lost
    stamp                Space.info.opened_at, this kernel's start
    system.ensure()      /.init, made where missing: init made it already,
                         and it is idempotent, so one removed by hand comes back
    system.start()       /.init's run asked for, unless it has a live one
    loop                 one arm per live run, never returning
      finally close      what this kernel started and left live, ended interrupted

At boot the kernel runs ``/.init`` and nothing else; ``/.init`` starts its
boot list. The stamp comes before anything runs: init and the supervisor
read ``opened_at`` to tell a run of this kernel from an earlier one. Asks
made before the start (by nav, by an ``open``) are left pending by reap and
started by the loop.

It works on the shapes and on what it finds in context: the stores bound,
the kernel's mp pool, and :func:`~.kernel.bound`. It names no file, path,
backend of a store, or process: the assembly around it brings them.
"""

from __future__ import annotations

import nu
import nustd.kv
import nustd.time
from nuspace import system
from nuspace.ops.brackets import atomic
from nuspace.shapes import Space

from .close import close
from .kernel import loop
from .live import init_live
from .reap import reap


__all__ = ["driver", "init"]


def init() -> nu.Nu:
    """The kernel's init: the live indexes' sets, one commit, then ``/.init``. Idempotent.

    Needs the stores bound and core's init run before it. Writes what is
    missing and leaves what is there; runs nothing.
    """
    return nustd.kv.atomic(init_live()) >> system.ensure()


def _stamp() -> nu.Nu:
    """``Space.info.opened_at``, now. One commit. Only the kernel writes it."""
    return atomic(Space.info.opened_at.set(nustd.time.time()))


def driver() -> nu.Nu:
    """The kernel, its whole life: reap, stamp, ``/.init``, then the loop, ``finally`` close.

    Never returns. Needs the stores bound, the kernel's mp pool and
    :func:`~.kernel.bound` around it; makes none of them. Cancelled, the
    loop's arms drain first (each lets its carrier go), then close ends
    what is still live, while the stores and the pool are still bound.
    """
    return (
        reap()
        >> _stamp()
        >> system.ensure()
        >> system.start()
        >> nu.TryCatch(loop(), finally_=close())
    )
