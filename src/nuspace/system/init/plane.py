"""``/.init``: the plane the kernel seeds and runs at boot; it starts the planes on its boot list.

Its prog is fixed (:data:`PROG`): one process, its cells run in it, each
supervised (``nuspace.supervise`` in process, ``until_no_live_runs``). Its
one cell, ``main``, runs :func:`driver`. The kernel asks for ``/.init``'s
run at boot (``nuspace.system.start``) and runs nothing else; init asks
for the rest. A plane on the boot list (:class:`~.shapes.Boot`) gets one
run ``by`` init in every open, unless it already ran in this open:

    on the list, there, not supervised, not live, no run since the open   run.add(by="init")
    anything else                                                         left alone

A supervised plane is the supervisor's: it runs one at every open itself,
so init leaves it alone and a plane booted and supervised gets one run, not
two.

"Since the open" is a run created at or after ``Space.info.opened_at``,
which the kernel stamps before it runs anything. So a pass is idempotent:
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
from nuspace.ops.brackets import atomic
from nuspace.shapes import Space
from nuspace.utils import keys_of
from nuspace.utils.policies import report, restarting
from nuspace.utils.tree import alive

from .. import supervisor
from .shapes import NAME, boot_list


__all__ = ["BY", "CELL", "MAIN", "PROG", "driver"]


#: What the runs init asks for are recorded as ``by``.
BY = "init"

#: The plane's prog: its cells in its one process, each supervised, over once none is live.
#: Fixed: the kernel writes it when it seeds ``/.init``.
PROG = """\
import nu
import nuspace


def out():
    return nu.Race(nuspace.supervise(), nuspace.until_no_live_runs())
"""

#: Its one cell's name.
MAIN = "main"

#: Its one cell's prog: the driver lives here, the store holds this.
CELL = """\
from nuspace.system.init import plane


def out():
    return plane.driver()
"""


def _supervised(plane: nu.Str) -> nu.Bool:
    """Whether the supervisor keeps the plane up, so its runs are the supervisor's.

    The supervisor plane itself is never skipped: init is what brings it up.
    """
    policy = supervisor.supervised_of(plane)
    return policy.and_(plane != supervisor.plane_id())


def _due(plane: nu.Str) -> nu.Bool:
    """Whether a listed plane is to be run now. A read: a few point reads, O(depth) for liveness.

    It is there, not removed, not supervised, has no live run, and its
    newest run (if any) is older than this open.
    """
    runs = Space.run_indexes.history[plane].ids
    opened = Space.info.opened_at.fallback(0.0)
    newest = Space.runs[runs.last()].created_at
    ran = nu.Bool(nu.If(runs.exists(), newest >= opened, False))
    there = nu.Bool(nu.If(Space.nodes.contains(plane), alive(plane), False))
    return (
        there.and_(_supervised(plane).not_())
        .and_(ops.run.any_live(plane).not_())
        .and_(ran.not_())
    )


def _up(plane: nu.Str) -> nu.Nu:
    """One listed plane run if it is due, check and run in one commit. A raise is reported."""
    up = atomic(nu.IfDo(_due(plane), ops.run.add(plane, by=BY)))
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
