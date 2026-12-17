"""The test planes' prog: every child once, through ``cell_body``, the run over when all are.

nuspace ships no composition (how a plane runs its children is nuverse's
policy, its progs). The kernel tests still need a plane prog, so
this is the least one over the kernel contract: the plane's live children
read once at start, each run once through ``cell_body`` as an attempt of
its own child Run (``run.ensure_child``), all at once, in this process or
each on a carrier of its own (its carrier recorded with ``run.start``). No
reconcile: a child added, edited, restarted or removed mid run is not
followed (nuverse's prog tests cover that).
"""

from __future__ import annotations

import nu
import nuspace
from nuspace.kernel.here import Here, here_id
from nuspace.ops.brackets import atomic
from nuspace.shapes import Space
from nustd.pool.pools import mp


__all__ = ["once"]


class _Child(nu.Shape):
    """One child's own Run, once ensured."""

    run = nu.StrRef.slot()


def _body(
    cell: nu.ObjectRef,
    run: nu.ObjectRef,
    env: nu.ObjectRef,
    version: nu.ObjectRef,
    ran: nu.ObjectRef,
) -> nu.Nu:
    return nuspace.cell_body(cell, run=nu.Str(run), env=env, version=version, ran=ran)


def _own_process(**args: nu.Nu) -> nu.Nu:
    """``_body`` on a carrier of its own from this process's mp pool, recorded, let go once it ends."""
    pool = mp.Pool()

    def held(carrier: nu.ObjectRef) -> nu.Nu:
        placed = atomic(nuspace.run.start(args["run"], carrier=nu.Dict(carrier)))
        hosted = placed >> pool.teleport(_body, carrier, **args)
        return nu.TryCatch(hosted, finally_=pool.stop(carrier))

    return nu.let(held, carrier=pool.launch())


def once(*, own: bool = False) -> nu.Nu:
    """Every live child of the running plane once, at once; over when every one is.

    Args:
        own: Each child on a carrier of its own (``parallel.once.multiproc``'s placement),
            else every child a task here (``parallel.once.async``'s).
    """

    def child(c: nu.ObjectRef) -> nu.Nu:
        node = nu.Str(c)
        mine = nu.Str(_Child.run)

        def run(version: nu.ObjectRef, ran: nu.ObjectRef) -> nu.Nu:
            args = {
                "cell": nu.List(Here.cell) + nu.List.of(node),
                "run": mine,
                "env": Here.env,
                "version": version,
                "ran": ran,
            }
            return _own_process(**args) if own else nu.let(_body, **args)

        ensured = atomic(nuspace.run.ensure_child(Here.run, node, into=_Child.run))
        version = atomic(Space.nodes[node].prog_version.fallback(0))
        ran = atomic(Space.runs[mine].token.fallback(""))
        return nu.let(_Child, ensured >> nu.let(run, version=version, ran=ran), run="")

    children = atomic(nuspace.plane.children(here_id()))
    return nu.let(lambda kids: nu.ForEachParAsync(kids, child), kids=children)
