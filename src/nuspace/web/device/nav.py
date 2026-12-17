"""nav: the driver that runs what the slots show, as a kernel runs a process. One arm per open slot.

For each slot in ``Conn.connections[sid].slots`` whose viewer is the plane
(:func:`~nuspace.web.ops.viewer_of`, the slot's override first), nav adds a
run of its plane for the slot (``run.add`` with
``env={"web": {"sid": sid, "slot": slot, "plane": plane, "address": address}}``,
``address`` where this web serves its tab sessions, read by the ``.web``
selector of every node in the run; the Run's own id goes in as ``run`` in
the same commit, where every Run below it draws) and records it in the
slot (``Slot.run``).
The slot keeps that one Run for as long as it is open: a restart is a new
attempt on it, never a new record.

    slot opened         a run added, recorded in the slot
    slot closed         its run stopped (interrupted, killed past the grace)
    tab navigated away  the slots it no longer lists: their runs stopped
    tab closed or lost  every slot's run stopped (the device closes the tab
                          on every way out, a dropped connection included)
    run reaped          (ended by a kernel's close or reap) restarted in
                          place; with no row, a fresh one added
    restart asked       (a new ``Slot.restart`` token: the menu's "Restart", or a
                          cell restart in a run that is over) the run
                          restarted in place, a new attempt
    run over            nothing: a run that failed or was stopped stays so,
                          its drawn output stays, until a restart is asked

A web plane's prog serves (nuverse's ``parallel.serve.*``): its run never
ends on its own, an empty plane's included, and its reconcile starts a
cell added or edited by anyone, from any tab or op. So nav never watches
a run's cells and never restarts a run because it ended: the slot holds
the run for as long as it is open, and closing the slot ends it.

A slot is its own: two slots on one plane are two runs, each drawing in
its own slot (the ``.web`` selector roots the ui under ``env["web"]["slot"]``).

Level: an open slot wants one live run. A run a kernel ended without
anyone asking (:data:`~nuspace.kernel.CLOSED` at a clean stop,
``lost`` at the reap after a crash) is restarted, and the next kernel to
run begins it, so web never cares when the kernel restarts. A run that
ended any other way waits for the restart token, so a plane that crashes
never loops.

Only slots the plane draws own a run. A slot on a plane that is not in
the space, or one the explorer draws (a plane without the ``web`` class, or
a slot whose override says ``explorer``: :func:`~nuspace.web.ops.viewer_of`),
waits for that to change before its run: opening a plane in a browser never runs one not tagged for it. A removed
plane's runs are stopped by the dispatcher.

The stop wraps every turn of the open, so a slot closed mid start, a tab
going and nav itself stopping all leave nothing live behind. A start that
raises (the plane removed or not runnable) is reported and the slot waits
for its next restart token: nav catches per slot and never ends for one.
The wait before the start is not the start: a watch of it that fails (the
notification server away) raises out of the turn, which is run again on
the same Run. An arm may outlive
its slot's row by a moment (the tab closed as it started): it reads no
plane, starts nothing and says nothing until it is cancelled.

Level the other way too: a live run nav asked for wants an open slot.
:func:`stop_closed` stops the ones whose slot is gone, on every tab opened
or closed and on the re-checks: what an arm's stop does on its way out,
done again from the store, so a stop that never landed (its arm cancelled
in the middle of it) leaves a run live for a moment, not until web starts
again. It reads nav's own live runs (``nuspace.run.live_by``), never every
live run.

Re-checks: the folds over tabs and slots and the waits re-read the store
on the standard schedule, so a missed notification is late, never lost.
The tabs are few and do not grow with the space, so the fold over them
stays cheap. nav runs in web's driver, beside the tabs it serves.
"""

from __future__ import annotations

import nu
import nuspace
from nuspace.cell import Cell
from nuspace.kernel import CLOSED
from nuspace.ops.brackets import atomic
from nuspace.shapes import EXIT_LOST, STATE_ENDED
from nuspace.utils import keys_of
from nuspace.utils.policies import report, restarting

from ..ops import viewer_of
from ..shapes import VIEWER_PLANE, Conn
from ..tab.selectors import NAMESPACE


__all__ = ["BY", "nav", "slot", "stop_closed", "stop_left"]


#: What runs nav adds are recorded as ``by``.
BY = "nav"

_RECHECK = {"after": nu.RECHECK_AFTER, "every": nu.RECHECK_EVERY}

_tabs = Conn.connections

_runs = nuspace.Space.runs


def _gone(run: nu.Str) -> nu.Bool:
    """Whether ``run`` was ended by a kernel and not by anyone asking: no row, or ended ``CLOSED`` or ``lost``.

    ``""`` (no run was added: its start failed) is never gone, so a failing
    start waits for the restart token. A Run restarted reads ``pending``,
    so it is not gone while its stale end waits for the next attempt.
    """
    row = _runs[run]
    error = row.error.fallback("")
    lost = row.exit.fallback("") == EXIT_LOST
    ended = row.state.fallback("") == STATE_ENDED
    by_kernel = ended.and_((error == CLOSED).or_(lost))
    return (run != "").and_(nu.Bool(nu.If(_runs.contains(run), by_kernel, True)))


def stop_left() -> nu.Nu:
    """Every live run nav asked for, stopped. One commit. Cost: O(nav's live runs).

    Run as web starts, after Conn is cleared: no tab of a web before
    survives, so nothing should draw on one.
    """
    return atomic(nu.ForEachDo(nuspace.run.live_by(BY), lambda r: nuspace.run.stop(nu.Str(r))))


def stop_closed() -> nu.Nu:
    """Every live run nav asked for whose slot is not open any more, stopped. One commit.

    A run names its tab and slot in its env. One whose tab or slot has no
    row is held by no arm: its arm's stop was cut, or never ran. A run
    stopped already is left alone. nav's runs are top level, so only the
    top-level live index is read. A slot open again under the same
    id keeps what was asked for it: which of its runs is the one its arm
    holds is the arm's to say, not the store's. Cost: O(nav's live runs),
    never every live run.
    """

    def stopped(at: nu.Nu) -> nu.Nu:
        run = nu.Str(at)
        row = _runs[run]
        on = nu.Dict(nu.Dict(row.env.fallback({})).get_item(NAMESPACE, {}))
        tab, slot = nu.Str(on.get_item("sid", "")), nu.Str(on.get_item("slot", ""))
        open_ = nu.Bool(nu.If(_tabs.contains(tab), _tabs[tab].slots.contains(slot), False))
        asked = row.stopped_at.exists().not_()
        return nu.IfDo(asked.and_(open_.not_()), nuspace.run.stop(run))

    return atomic(nu.ForEachDo(nuspace.run.live_by(BY), stopped))


def _turn(
    sid: nu.Str,
    slot: nu.Str,
    opened: nu.Str,
    token: nu.Str,
    address: nu.Str,
    made: nu.ObjectRef,
    held: nu.ObjectRef,
) -> nu.Nu:
    """One turn of the slot's run: asked for under ``token``, then held until the token moves off it or the run is gone.

    ``made`` is the Run the open keeps, ``""`` until it is added, and
    ``held`` the token it was last asked under. With no Run yet (or one
    whose row went) the turn adds one and records it in the slot; with one,
    it restarts it in place when the token moved or a kernel ended it,
    else asks nothing (a turn run again after its wait raised). Only for
    the open ``opened`` names: a slot listed again with another plane or
    viewer is rewritten in place under a new token, and the arm of the old
    open, about to be cancelled, must not start what the new one will.
    ``address`` goes in the run's env, for its nodes to open their tab
    sessions at.
    """
    slots = _tabs[sid].slots
    mine = slots[slot].opened.fallback("") == opened
    asked = slots[slot].restart
    plane = nu.Str(slots[slot].plane.fallback(""))
    on = nu.Dict.of(sid=sid, slot=slot, plane=plane, address=address)
    env = nu.Dict.of(**{NAMESPACE: on})

    # A plane made in the same breath may land after its slot opened, and
    # only a slot the plane draws owns a run: wait for both, on the
    # plane's ``classes``. The add writes them, and so does a plane given
    # ``web`` while its slot is open.
    # No plane read: the slot's row went (its tab closed), and the arm is about to be cancelled.
    override = nu.Str(slots[slot].viewer.fallback(""))
    drawn = nuspace.cell.exists(Cell.from_id(plane)).and_(
        viewer_of(plane, override) == VIEWER_PLANE
    )
    shown = nu.Bool(nu.If((plane == "").or_(mine.not_()), False, drawn))
    landing = nuspace.Space.nodes[plane].classes.on_change()
    on_web = nu.WaitUntil(atomic(landing), atomic(shown), **_RECHECK)

    run = nu.Str(made)
    known = nu.Bool(nu.If(run == "", False, _runs.contains(run)))
    again = (nu.Str(held) != token).or_(_gone(run))
    named = nu.Dict.of(**{NAMESPACE: on.merge(nu.Dict.of(run=run))})
    added = nu.IfDo(
        plane != "",
        nuspace.run.add(Cell.from_id(plane), by=BY, env=env, into=made)
        >> _runs[run].env.set(named),
    )
    ask = atomic(nu.IfDo(known, nu.IfDo(again, nuspace.run.restart(run)), added))
    # The slot may have closed meanwhile: never write a slot back into being.
    open_now = nu.If(slots.exists(), slots.contains(slot).and_(mine), False)
    fresh = slots[slot].run.fallback("") != run
    remember = atomic(nu.IfDo(nu.Bool(open_now).and_(fresh), slots[slot].run.set(run)))
    # Only the ask is caught: a wait that raised is a watch that failed, and
    # the turn runs again. Said by the slot: its plane is a Conn read, and the
    # catch holds no bracket.
    started = nu.TryCatch(
        ask >> remember >> held.set(token), catch=lambda err: report("nav", slot, err)
    )
    # The slot's restart token, written at its open, so its row deleted (the slot or
    # its tab closed) notifies it too; and the run's state, which its end and a
    # restart write. Never the run's output.
    changed = nu.OnAny(asked.on_change(), _runs[run].state.on_change())
    # A row that went reads the turn's own token: not a restart. Its arm is
    # cancelled for it, and the stop runs once, on that way out.
    over = (asked.fallback(token) != token).or_(_gone(run))
    moved = nu.WaitUntil(atomic(changed), atomic(over), **_RECHECK)
    return on_web >> started >> moved


def slot(sid: nu.StrArg, slot: nu.StrArg, opened: nu.StrArg, address: nu.StrArg) -> nu.Nu:
    """One open of a slot: one run, asked for and restarted in place per restart token or gone run, for as long as it is open. Never returns.

    Cancelled when the slot closes, which stops its run.

    Args:
        sid: The tab.
        slot: The slot id in it.
        opened: The open's token (``Slot.opened``): the arm acts for that open only.
        address: ``host:port`` where web serves its tab sessions, named in each run's env.
    """
    sid, slot, opened, address = nu.Str(sid), nu.Str(slot), nu.Str(opened), nu.Str(address)
    asked = _tabs[sid].slots[slot].restart

    def kept(made: nu.ObjectRef, held: nu.ObjectRef) -> nu.Nu:
        turn = nu.let(
            lambda token: _turn(sid, slot, opened, nu.Str(token), address, made, held),
            token=atomic(asked.fallback("")),
        )
        # From the start of the add on: before the add lands ``made`` reads ``""``,
        # which stops nothing.
        run = nu.Str(made)
        stop = nu.IfDo(run != "", atomic(nuspace.run.stop(run)))
        return nu.TryCatch(nu.ForeverDo(restarting(turn, "nav", slot)), finally_=stop)

    return nu.let(kept, made="", held="")


#: Between a slot id and its ``opened`` token in an arm's key. Never in an id.
_OPEN = ":"


def _tab(sid: nu.Str, address: nu.Str) -> nu.Nu:
    """One tab: :func:`slot` per slot, opens and closes included. Never returns.

    Keyed by the slot and its ``opened`` token: a slot opened again (closed
    and reopened, or listed with another plane) is a new arm, its old run
    stopped.
    """
    slots = _tabs[sid].slots

    def opening(at: nu.Nu) -> nu.Str:
        p = nu.Str(at)
        return p + _OPEN + nu.Str(slots[p].opened.fallback(""))

    listed = keys_of(slots).iter().map(opening).to_list()
    return nu.ReconcileLatestEach(
        atomic(listed),
        # Each slot's ``opened``, written at every open: a slot closed, or the tab, deletes
        # its row, which notifies it too.
        atomic(slots.on_descendants_change("*", "opened")),
        lambda at: slot(
            sid, nu.Str(nu.Str(at).partition(_OPEN)[0]), nu.Str(at).partition(_OPEN)[2], address
        ),
        **_RECHECK,
    )


def nav(address: nu.StrArg) -> nu.Nu:
    """The nav driver: :func:`slot` for every slot of every open tab, and :func:`stop_closed` beside it. Never returns.

    A tab's arm lives while its id is listed: a tab closed cancels it, and
    its slots' stops run on the way out. The fold re-reads the tabs on the
    standard schedule, so a tab whose notice was lost still gets its arm,
    and a notice on a tab already followed restarts nothing.

    Needs the stores bound (Space and Conn), and a kernel somewhere to
    make the runs it adds true; none up, they wait for the next.
    Only web's driver runs it.

    Args:
        address: ``host:port`` where web serves its tab sessions, named in
            the env of every run it adds.
    """
    address = nu.Str(address)
    slots = nu.ReconcileLatestEach(
        atomic(keys_of(_tabs)),
        atomic(_tabs.on_children_change()),
        lambda sid: restarting(_tab(nu.Str(sid), address), "nav", nu.Str(sid)),
        **_RECHECK,
    )
    swept = nu.Reconcile(atomic(_tabs.on_children_change()), stop_closed(), **_RECHECK)
    return nu.ParallelAsync(slots, restarting(swept, "nav", "sweep"))
