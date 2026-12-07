"""The workers' context: what every worker comes up holding, built from the same bindings as its parent.

A worker binds the same stores, on the same backends and notifier, as the
process that spawned it, so a cell run reads and writes what everybody
else does. The assembly hands in its bindings, the very term it opens its
own stores with, so no worker rebuilds them its own way. The pool gets
this context pickled and enters it in the child.

What a worker needs of its parent's run, eg the space's root, is no term
the worker could run: it is a value of the parent's. So the pool takes its
init as a query, run where the pool opens, yielding the bracket the
workers enter, the parent's values in it as plain values.

A worker is a carrier of one ``nustd.pool`` mp pool, and a carrier runs one
run at a time: the dispatcher hosts one kernel run on each. Inside that
bracket every worker also holds a tasks pool tagged :data:`CELLS_TAG`, for
a prog running its cells as tasks in its one process, and an mp pool of
its own built the same way (no spares, so it spawns nothing until a prog
launches a carrier), so a prog there places a cell in a process of its
own, and a plane run there can do the same one level down.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
from nuspace.selector import bound as _selectors_bound
from nustd.pool.fabric import POLITE
from nustd.pool.pools import mp, tasks

from .resources import Warmed


if TYPE_CHECKING:
    from collections.abc import Sequence

    from nu.context import Provide
    from nuspace.selector import Entry


__all__ = [
    "CELLS_TAG",
    "DEFAULT_GRACE",
    "DEFAULT_NAME",
    "DEFAULT_SPARES",
    "worker_context",
    "worker_pool",
]


#: The tag of the tasks pool every worker holds, for cells sharing its process.
CELLS_TAG = "nuspace.cells"


#: Process name prefix for the pool's workers, so a space shows in a process list.
DEFAULT_NAME = "nuspace"

#: How many idle workers the pool keeps up: one for the plane being opened,
#: one for the tab beside it.
DEFAULT_SPARES = 2

#: Seconds a worker gets to end once let go, or when the space closes: torn
#: down politely, killed past it.
DEFAULT_GRACE = 2.0


def worker_context(
    bindings: nu.Nu,
    blobs: Provide,
    search: Provide,
    *,
    selectors: Sequence[tuple[str, Entry]] = (),
) -> nu.With:
    """What every worker comes up holding. Pickled to the child, entered there.

    Process scope only, since the pool pays it on every launch: the stores
    as the assembly binds them, the blob store, the text index, the
    selectors progs load with and the warm module cache. Whatever one run
    needs rides in its body, its mem shapes in frames of their own.

    Args:
        bindings: Every store bound to its navigators, the same term the
            assembly opens its own stores with. Must pickle.
        blobs: The blob store's spec (``nuspace.Blobs``).
        search: The text index's spec (``nuspace.Search``): every prog
            loaded here keeps its marked strings in it.
        selectors: The kernel's selector entries, in ``load``'s order
            (``nuspace.selector.ordered``). They cross through cloudpickle.
    """
    return nu.With(
        bindings, blobs, search, _selectors_bound(selectors), nu.Provide(Warmed, kwargs={})
    )


def _holding_cells(init: nu.Nu, grace: float, name: str = DEFAULT_NAME) -> nu.With:
    """``init``'s bracket with the cells' tasks pool and a nested mp pool inside it.

    The tasks pool's close fits in the polite part of the worker's stop, so
    a cell still going there is cancelled in time to unwind. The nested mp
    pool's carriers enter this same bracket, built where that pool opens,
    so nesting goes as deep as progs place it and costs nothing unused.
    """
    nested = worker_pool(nu.Literal(init), name=name, spares=0, grace=grace)
    cells = tasks.pool(name="cells", grace=POLITE * grace, tags=(CELLS_TAG,))
    return nu.With(init, cells, nested)


def worker_pool(
    init: nu.Nu,
    *,
    name: str = DEFAULT_NAME,
    spares: int = DEFAULT_SPARES,
    grace: float = DEFAULT_GRACE,
) -> nu.Provide:
    """The fleet, every worker holding what ``init`` yields and the cells' tasks pool. Closing stops them all.

    ``mp.pool`` quotes its ctx, a bracket fixed when the tree is built; this
    is its ``Provide`` with the ctx computed where the pool opens instead.

    Args:
        init: A query yielding the bracket every worker enters, eg a
            ``nu.Literal(factory=...)`` building :func:`worker_context`
            from the run's values. It must pickle.
        name: Process name prefix.
        spares: Idle workers to keep up, so a launch does not wait for a spawn.
        grace: Seconds a worker gets to end, polite first, killed past it.
    """
    ctx = nu.Literal(factory=_holding_cells, init=init, grace=grace, name=name)
    options = {"ctx": ctx, "name": name, "spares": spares, "grace": grace}
    return nu.Provide(mp.ProcessPool, kwargs=options)
