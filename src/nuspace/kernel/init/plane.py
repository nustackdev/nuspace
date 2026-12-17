"""``/.init``: the plane the kernel seeds and runs at boot; it starts the planes on its boot list.

Its prog is fixed (:data:`PROG`, :func:`run_main`): it takes its one
cell, ``main``, and runs it through ``cell_body`` in its own process as a
child Run of init's Run, and nothing more (no reconcile: an edit to
``main`` lands at the next attempt of ``/.init``, a stop or an interrupt
of ``main`` ends init's attempt). ``main`` runs :func:`driver`. The
kernel asks for ``/.init``'s run at boot (:func:`~.planes.start`) and
runs nothing else; init asks for the rest. A plane on the boot list
(:class:`~.shapes.Boot`) gets one run ``by`` init in every open, unless it
already ran in this open:

    on the list, there, not held, not live, no run since the open         run.add(by="init")
    anything else                                                         left alone

A held plane is another system plane's (the supervisor holds what it
supervises, :func:`~.ops.hold`): it runs one at every open itself, so init
leaves it alone and a plane booted and supervised gets one run, not two.

"Since the open" is a Run whose latest attempt began at or after
``Space.info.opened_at`` (its creation, for one never begun), which the
kernel stamps before it runs anything. So a pass is idempotent:
a booted plane whose run ended stays down until the next open (bringing
it back is the supervisor's job), and booting a plane mid open runs it
once, now.

The driver is a level flow on the boot list with the standard re-checks:
a missed notification is a late boot, never a lost one. Each plane's check
and its run are one commit. A raise is caught per plane and reported, so
one bad entry never stops the others; one outside them restarts the
driver. Cost: O(boot list) per pass.
"""

from __future__ import annotations

import nu
from nuspace import ops
from nuspace.cell import Cell
from nuspace.kernel.here import Here, here_id
from nuspace.ops.brackets import atomic
from nuspace.shapes import Space
from nuspace.utils import keys_of
from nuspace.utils.policies import report, restarting
from nuspace.utils.tree import alive

from ..body import cell_body
from .shapes import NAME, boot_list, held_list


class _Main(nu.Shape):
    """``main``'s own Run under init's, once ensured."""

    run = nu.StrRef.slot()


__all__ = ["BY", "CELL", "MAIN", "PROG", "driver", "run_main"]


#: What the runs init asks for are recorded as ``by``.
BY = "init"

#: The plane's prog: its one cell run through ``cell_body``, in its one process.
#: Fixed: the kernel writes it when it seeds ``/.init``.
PROG = """\
from nuspace.kernel.init import plane

out = plane.run_main()
"""

#: Its one cell's name.
MAIN = "main"

#: Its one cell's prog: the driver lives here, the store holds this.
CELL = """\
from nuspace.kernel.init import plane

out = plane.driver()
"""


def run_main() -> nu.Nu:
    """``/.init``'s prog: its one cell through ``cell_body``, a child Run of init's Run, to its end.

    The cell is the plane's first child (``main``). Its Run is ensured
    under init's (``run.ensure_child``), then one attempt runs on the prog
    version and restart token it has now. Nothing more: no reconcile, no
    other cell. A window of one live child, one commit and two point reads,
    then the cell's body.
    """
    mine = nu.Str(_Main.run)

    def run(main: nu.ObjectRef, version: nu.ObjectRef, ran: nu.ObjectRef) -> nu.Nu:
        chain = Here.cell + nu.List.of(main)
        return cell_body(chain, run=mine, env=Here.env, version=version, ran=ran)

    def found(main: nu.ObjectRef) -> nu.Nu:
        ensured = atomic(ops.run.ensure_child(Here.run, main, into=_Main.run))
        version = atomic(Space.nodes[main].prog_version.fallback(0))
        ran = atomic(Space.runs[mine].token.fallback(""))
        return ensured >> nu.let(run, main=main, version=version, ran=ran)

    held = nu.let(found, main=atomic(ops.node.children(here_id(), limit=1)[0]))
    return nu.let(_Main, held, run="")


def _held(plane: nu.Str) -> nu.Bool:
    """Whether another system plane keeps the plane up, so its runs are that plane's. One point read."""
    held = held_list(here=True)
    return nu.Bool(nu.If(held.exists(), held.contains(plane), False))


def _due(plane: nu.Str) -> nu.Bool:
    """Whether a listed plane is to be run now. A read: a few point reads, O(depth) for liveness.

    It is there, not removed, not held, has no live Run, and its newest
    Run (if any) did not begin an attempt in this open (nor was made in it,
    for one never begun).
    """
    runs = Space.run_indexes.history[plane].ids
    opened = Space.info.opened_at.fallback(0.0)
    newest = Space.runs[runs.last()]
    began = newest.started_at.fallback(newest.created_at)
    ran = nu.Bool(nu.If(runs.exists(), began >= opened, False))
    there = nu.Bool(nu.If(Space.nodes.contains(plane), alive(plane), False))
    return there.and_(_held(plane).not_()).and_(ops.run.any_live(plane).not_()).and_(ran.not_())


def _up(plane: nu.Str) -> nu.Nu:
    """One listed plane run if it is due, check and run in one commit. A raise is reported."""
    up = atomic(nu.IfDo(_due(plane), ops.run.add(Cell.from_id(plane), by=BY)))
    return nu.TryCatch(up, catch=lambda err: report(NAME, plane, err))


def driver() -> nu.Nu:
    """The init driver: every due plane on the boot list run, at open and on every list change.

    Never returns. Bracketed per step: each plane is its own commit. A
    raise outside a plane's step (reading the list) is reported and the
    driver runs again (``restarting``).
    """
    planes = boot_list(here=True)
    listed = keys_of(planes)
    one_pass = nu.ForEachDo(atomic(listed), lambda p: _up(nu.Str(p)))
    flow = nu.Reconcile(
        atomic(planes.on_children_change()),
        one_pass,
        after=nu.RECHECK_AFTER,
        every=nu.RECHECK_EVERY,
    )
    return restarting(flow, NAME)
