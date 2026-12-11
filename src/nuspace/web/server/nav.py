"""nav: the driver that runs what the panes show, as a kernel runs a process. One arm per open pane.

For each pane in ``Conn.connections[sid].panes`` that draws through the web
viewer, nav adds a run of its plane for the pane (``run.add`` with
``env={"web": {"sid": sid, "pane": pane, "plane": plane}}``) and records it
in the pane (``Pane.run``):

    pane opened         a run added, recorded in the pane
    pane closed         its run stopped (interrupted, killed past the grace)
    tab navigated away  the panes it no longer lists: their runs stopped
    tab closed or lost  every pane's run stopped (the device closes the tab
                          on every way out, a dropped connection included)
    run reaped          (ended by a kernel's close or reap, or no row) a
                          fresh one added
    restart asked       (a new ``Pane.restart`` token: the menu's "Restart", or a
                          cell restart with no live run) the run stopped, a
                          fresh one added
    run over            nothing: a run that failed or was stopped stays so,
                          its drawn output stays, until a restart is asked

A web plane's prog serves (nuverse's ``parallel.serve.*``): its run never
ends on its own, an empty plane's included, and its reconcile starts a
cell added or edited by anyone, from any tab or op. So nav never watches
a run's cells and never restarts a run because it ended: the pane holds
the run for as long as it is open, and closing the pane ends it.

A pane is its own: two panes on one plane are two runs, each drawing in
its own pane (the ``.web`` selector roots the ui under ``env["web"]["pane"]``).

Level: an open pane wants one live run. A run a kernel ended without
anyone asking (:data:`~nuspace.kernel.CLOSED` at a clean stop,
``lost`` at the reap after a crash) is asked for again, and the next
kernel to run starts it, so web never cares when the kernel restarts. A
run that ended any other way waits for the restart token, so a plane that
crashes never loops.

Only web-viewer panes own a run. A pane on a plane that is not in the
space, or one the inspector draws (a plane without the ``web`` class:
:func:`~nuspace.web.ops.viewer_of`), waits for that to change before its
run: opening a plane in a browser never runs one not tagged for it. A removed
plane's runs are stopped by the dispatcher.

The stop wraps the start, so a pane closed mid start, a tab going and nav
itself stopping all leave nothing live behind. A start that raises (the
plane removed or not runnable) is reported and the pane waits for its next
restart token: nav catches per pane and never ends for one. The wait before
the start is not the start: a watch of it that fails (the notification
server away) raises out of the turn, which is run again. An arm may outlive
its pane's row by a moment (the tab closed as it started): it reads no
plane, starts nothing and says nothing until it is cancelled.

Level the other way too: a live run nav asked for wants an open pane.
:func:`stop_closed` stops the ones whose pane is gone, on every tab opened
or closed and on the re-checks: what an arm's stop does on its way out,
done again from the store, so a stop that never landed (its arm cancelled
in the middle of it) leaves a run live for a moment, not until web starts
again.

Re-checks: the folds over tabs and panes and the waits re-read the store
on the standard schedule, so a missed notification is late, never lost.
nav runs in web's driver, beside the tabs it serves.
"""

from __future__ import annotations

import nu
import nuspace
from nuspace.cell import Cell
from nuspace.kernel import CLOSED
from nuspace.ops.brackets import atomic
from nuspace.shapes import EXIT_LOST
from nuspace.utils import keys_of
from nuspace.utils.policies import report, restarting

from ..ops import viewer_of
from ..shapes import VIEWER_WEB, Conn
from ..tab.selectors import NAMESPACE


__all__ = ["BY", "nav", "pane", "stop_closed", "stop_left"]


#: What runs nav adds are recorded as ``by``.
BY = "nav"

_RECHECK = {"after": nu.RECHECK_AFTER, "every": nu.RECHECK_EVERY}

_tabs = Conn.connections

_runs = nuspace.Space.runs


def _gone(run: nu.Str) -> nu.Bool:
    """Whether ``run`` was ended by a kernel and not by anyone asking: no row, ``CLOSED`` or ``lost``.

    ``""`` (no run was added: its start failed) is never gone, so a failing
    start waits for the restart token.
    """
    row = _runs[run]
    error = row.error.fallback("")
    lost = row.exit.fallback("") == EXIT_LOST
    by_kernel = row.ended_at.exists().and_((error == CLOSED).or_(lost))
    return (run != "").and_(nu.Bool(nu.If(_runs.contains(run), by_kernel, True)))


def stop_left() -> nu.Nu:
    """Every live run nav asked for, stopped. One commit. Cost: O(live runs).

    Run as web starts, after Conn is cleared: no tab of a web before
    survives, so nothing should draw on one.
    """
    live = keys_of(nuspace.Space.run_indexes.live)

    def stopped(at: nu.Nu) -> nu.Nu:
        run = nu.Str(at)
        return nu.IfDo(_runs[run].by.fallback("") == BY, nuspace.run.stop(run))

    return atomic(nu.ForEachDo(live, stopped))


def stop_closed() -> nu.Nu:
    """Every live run nav asked for whose pane is not open any more, stopped. One commit. Cost: O(live runs).

    A run names its pane in its env. One whose tab or pane has no row is
    held by no arm: its arm's stop was cut, or never ran. A run asked to
    stop already is left alone. A pane open again under the same id keeps
    what was asked for it: which of its runs is the one its arm holds is the
    arm's to say, not the store's.
    """
    live = keys_of(nuspace.Space.run_indexes.live)

    def stopped(at: nu.Nu) -> nu.Nu:
        run = nu.Str(at)
        row = _runs[run]
        on = nu.Dict(nu.Dict(row.env.fallback({})).get_item(NAMESPACE, {}))
        sid, pane = nu.Str(on.get_item("sid", "")), nu.Str(on.get_item("pane", ""))
        open_ = nu.Bool(nu.If(_tabs.contains(sid), _tabs[sid].panes.contains(pane), False))
        mine = (row.by.fallback("") == BY).and_(row.interrupt_at.exists().not_())
        return nu.IfDo(mine.and_(open_.not_()), nuspace.run.stop(run))

    return atomic(nu.ForEachDo(live, stopped))


def _turn(sid: nu.Str, pane: nu.Str, token: nu.Str) -> nu.Nu:
    """One run of the pane: added, recorded, held until the token moves off ``token`` or the run is gone, stopped.

    The stop runs on every way out, from the start of the add on: before
    the add lands ``made`` reads ``""``, which stops nothing.
    """
    panes = _tabs[sid].panes
    asked = panes[pane].restart
    plane = nu.Str(panes[pane].plane.fallback(""))
    env = nu.Dict.of(**{NAMESPACE: nu.Dict.of(sid=sid, pane=pane, plane=plane)})

    # A plane made in the same breath may land after its pane opened, and
    # only a pane the web viewer draws owns a run: wait for both, on the
    # plane's ``classes``. The add writes them, and so does a plane given
    # ``web`` while its pane is open.
    # No plane read: the pane's row went (its tab closed), and the arm is about to be cancelled.
    drawn = nuspace.cell.exists(Cell.from_id(plane)).and_(viewer_of(plane) == VIEWER_WEB)
    shown = nu.Bool(nu.If(plane == "", False, drawn))
    landing = nuspace.Space.nodes[plane].classes.on_change()
    on_web = nu.WaitUntil(atomic(landing), atomic(shown), **_RECHECK)

    def held(made: nu.ObjectRef) -> nu.Nu:
        run = nu.Str(made)
        added = nuspace.run.add(Cell.from_id(plane), by=BY, env=env, into=made)
        add = atomic(nu.IfDo(plane != "", added))
        # The pane may have closed meanwhile: never write a pane back into being.
        open_now = nu.If(panes.exists(), panes.contains(pane), False)
        remember = atomic(nu.IfDo(open_now, panes[pane].run.set(run)))
        # Only the start is caught: a wait that raised is a watch that failed, and
        # the turn runs again. Said by the pane: its plane is a Conn read, and the
        # catch holds no bracket.
        started = nu.TryCatch(add >> remember, catch=lambda err: report("nav", pane, err))
        # The pane's restart token, written at its open, so its row deleted (the pane or
        # its tab closed) notifies it too; and the run's end, which writes its exit and
        # error in the same commit. Never the run's output.
        changed = nu.OnAny(asked.on_change(), _runs[run].ended_at.on_change())
        # A row that went reads the turn's own token: not a restart. Its arm is
        # cancelled for it, and the stop runs once, on that way out. A turn that
        # ended on the close as well would be in its stop when the cancel lands,
        # and a stop cut there leaves the run live with no pane.
        over = (asked.fallback(token) != token).or_(_gone(run))
        moved = nu.WaitUntil(atomic(changed), atomic(over), **_RECHECK)
        stop = nu.IfDo(run != "", atomic(nuspace.run.stop(run)))
        return nu.TryCatch(on_web >> started >> moved, finally_=stop)

    return nu.let(held, made="")


def pane(sid: nu.StrArg, pane: nu.StrArg) -> nu.Nu:
    """One open pane: a run per restart token or gone run, for as long as the pane is open. Never returns.

    Cancelled when the pane closes, which stops its run.
    """
    sid, pane = nu.Str(sid), nu.Str(pane)
    asked = _tabs[sid].panes[pane].restart
    turn = nu.let(lambda token: _turn(sid, pane, nu.Str(token)), token=atomic(asked.fallback("")))
    return nu.ForeverDo(restarting(turn, "nav", pane))


#: Between a pane id and its ``opened`` token in an arm's key. Never in an id.
_OPEN = ":"


def _tab(sid: nu.Str) -> nu.Nu:
    """One tab: :func:`pane` per pane, opens and closes included. Never returns.

    Keyed by the pane and its ``opened`` token: a pane opened again (closed
    and reopened, or listed with another plane) is a new arm, its old run
    stopped.
    """
    panes = _tabs[sid].panes

    def opening(at: nu.Nu) -> nu.Str:
        p = nu.Str(at)
        return p + _OPEN + nu.Str(panes[p].opened.fallback(""))

    listed = keys_of(panes).iter().map(opening).to_list()
    return nu.ReconcileLatestEach(
        atomic(listed),
        # Each pane's ``opened``, written at every open: a pane closed, or the tab, deletes
        # its row, which notifies it too.
        atomic(panes.on_descendants_change("*", "opened")),
        lambda at: pane(sid, nu.Str(nu.Str(at).partition(_OPEN)[0])),
        **_RECHECK,
    )


def nav() -> nu.Nu:
    """The nav driver: :func:`pane` for every pane of every open tab, and :func:`stop_closed` beside it. Never returns.

    Needs the stores bound (Space and Conn), and a kernel somewhere to
    make the runs it adds true; none up, they wait for the next.
    Only web's driver runs it.
    """
    panes = nu.ReconcileLatestEach(
        atomic(keys_of(_tabs)),
        atomic(_tabs.on_children_change()),
        lambda sid: restarting(_tab(nu.Str(sid)), "nav", nu.Str(sid)),
        **_RECHECK,
    )
    swept = nu.Reconcile(atomic(_tabs.on_children_change()), stop_closed(), **_RECHECK)
    return nu.ParallelAsync(panes, restarting(swept, "nav", "sweep"))
