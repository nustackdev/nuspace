"""A tail prog for tests and benches: a plane that runs only its newest cells. Not shipped.

``supervise`` kept to a window: the plane's newest ``page`` live cells
(``meta["page"]``, default :data:`PAGE`), read off the tail of its entries,
never all of them. Each cell in the window is supervised as ``supervise``
does (an edit or a restart runs it again). A cell the window leaves is
cancelled and stopped (``execs.stop``): the prog lets go of it, so a pane
unloads it even when it had finished on its own. One coming back is
restarted. What a pane loads follows: the window, and nothing else.

A plane stores :data:`SOURCE`, which imports this module where the run is
hosted, so ``_support`` must be importable there (tests and benches run the
kernel in process; a ``nuspace run`` needs ``tests/_lib`` on ``PYTHONPATH``).
"""

from __future__ import annotations

from nuverse.progs.blocks.children import child_change, depth, key, membership, stopped_out
from nuverse.progs.blocks.placements import in_process
from nuverse.progs.blocks.reconcile import arm, handed_env, item

import nu
from nu.lang import UNSET
from nuspace import ops
from nuspace.kernel.here import Here, here_id
from nuspace.ops.brackets import atomic
from nuspace.shapes import Space
from nuspace.shapes.node import PLANE


__all__ = ["PAGE", "SOURCE", "prog", "window"]


#: Cells run from the end when the plane's meta names no ``page``.
PAGE = 20

#: Entries read past the window, so a few removed ones never leave it short.
SLACK = 8

#: What a plane stores to run under this prog.
SOURCE = "# tail (tests)\nfrom _support.tail import prog\n\nout = prog()\n"


def window() -> nu.List:
    """The running plane's newest ``page`` live cells, oldest first. A read: O(page), never O(plane)."""
    plane = here_id()
    log = Space.entries[plane].children
    page = nu.Int(Space.nodes[plane].meta.get_item("page", PAGE))
    tail = nu.List(nu.list(log.reversed_keys(limit=page + SLACK)))

    def live(c: nu.Nu) -> nu.Bool:
        child = nu.Str(c)
        return log[child].removed_at.exists().not_().and_(Space.nodes[child].kind != PLANE)

    newest = nu.List(tail.iter().filter(live).to_list())[:page]
    return nu.List(newest[::-1])


def prog() -> nu.Nu:
    """Supervise the window's cells until the run is cancelled. Never returns."""

    def held(below: nu.ObjectRef) -> nu.Nu:
        each = arm(in_process, handed_env(UNSET), below)

        def child(c: nu.ObjectRef) -> nu.Nu:
            at = nu.Str(c)
            exec_key = key(at, below)
            run = Space.runs[Here.run]
            going = run.interrupt_at.exists().not_().and_(run.ended_at.exists().not_())
            back = nu.IfDo(
                atomic(stopped_out(at, below)), atomic(ops.execs.restart(Here.run, exec_key))
            )
            # Let go as the window leaves it; not as the run itself ends.
            gone = nu.TryCatch(
                atomic(nu.IfDo(going, ops.execs.stop(Here.run, exec_key))),
                catch=lambda _: nu.Noop(),
            )
            kept = nu.ReconcileLatest(
                atomic(item(at, below)), atomic(child_change(at, below)), each
            )
            return back >> nu.TryCatch(kept, finally_=gone)

        return nu.ReconcileLatestEach(atomic(window()), atomic(membership()), child)

    return nu.let(held, below=atomic(depth()))
