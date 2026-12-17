"""``nuspace.run``: the ops over ``Space.tickets`` and ``Space.runs``, one set for every level.

A Run is one execution of a node, top level and children alike. A
top-level Run is asked of the kernel (:func:`add`: ``/.init``, a slot's
plane, a boot-list plane, an agent's cell) and hosted by it; a child Run is
a cell a parent's prog runs, found under its parent by cell
(:func:`ensure_child`). Restart is a new attempt on the same Run, at every
level: no op here makes a record for a restart.

Three kinds of op:

- **asking**: :func:`add` (a Ticket and its top-level Run), :func:`ensure_child`.
- **observed**, by managers and bodies: :func:`start` (the carrier),
  :func:`begin` (a new attempt), :func:`end` (the attempt's end),
  :func:`settle` (an attempt its placement lost, or a live descendant of
  a Run ending). Calling those by hand records a fact nobody saw.
- **control**, any level unless said: :func:`interrupt`, :func:`stop`,
  :func:`kill` (top level only), :func:`restart`, and :func:`wait`.

A Run's ``state`` is one rule at every level: ``pending`` (no live attempt
and one is wanted), ``running`` (an attempt began and has not ended),
``ended`` (no live attempt and none wanted). A top-level Run is in the live
indexes while it is not ``ended``.

Declarative: nothing here starts or stops a process. The dispatcher hosts
top-level Runs and makes them true; a parent's prog does the same for its
children. Every op is a bare term the caller brackets (see :mod:`nuspace.ops`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.time
from nu.lang import UNSET, Unset
from nuspace.errors import Ended, Missing, Refused
from nuspace.shapes.node import ROOT
from nuspace.shapes.run import (
    EXIT_FAILED,
    EXIT_REVOKED,
    MANAGER_KERNEL,
    MANAGER_PROG,
    STATE_ENDED,
    STATE_PENDING,
    STATE_RUNNING,
)
from nuspace.shapes.space import Space
from nuspace.utils import MintId, keys_of
from nuspace.utils.checks import exit_known, node_live, row_known


if TYPE_CHECKING:
    from nuspace.cell import Cell


__all__ = [
    "STOP_GRACE",
    "add",
    "any_live",
    "begin",
    "child_of",
    "end",
    "ensure_child",
    "interrupt",
    "kill",
    "live_by",
    "live_of",
    "on_live_change",
    "restart",
    "settle",
    "start",
    "stop",
    "wait",
]


#: How long ``stop`` gives a top-level Run before its kill falls due, in seconds.
STOP_GRACE = 10.0

_idx = Space.run_indexes
_rows = Space.runs


# --- reads the ops share ------------------------------------------------------------


def _state(run: nu.StrArg) -> nu.Str:
    """The Run's ``state``, ``""`` for none. One point read."""
    return nu.Str(_rows[run].state.fallback(""))


def _top(run: nu.StrArg) -> nu.Bool:
    """Whether the Run is top level: no ``parent_run``. One point read."""
    return nu.Bool(_rows[run].parent_run.fallback("") == "")


def _parent_running(run: nu.StrArg) -> nu.Bool:
    """Whether a child Run's parent is ``running``; True at top level. Two point reads."""
    up = nu.Str(_rows[run].parent_run.fallback(""))
    return nu.Bool(nu.If(up == "", True, _state(up) == STATE_RUNNING))


def _by_kept(by: nu.StrArg) -> nu.Bool:
    """Whether ``live_by`` keeps Runs of ``by``: a named asker, in a space with the index. One point read.

    A Run with no ``by`` is in no asker's set: nothing sweeps those.
    """
    return nu.Bool(nu.If(nu.Str(by) == "", False, _idx.live_by.exists()))


def _live_in(run: nu.StrArg) -> nu.Nu:
    """A top-level Run into the live sets: ``live``, its node's and its asker's. Bare."""
    row = _rows[run]
    node = nu.Str(row.node)
    by = nu.Str(row.by.fallback(""))
    return (
        _idx.live.set_item(run, True)
        >> _idx.live_by_node[node].ids.set_item(run, True)
        >> nu.IfDo(_by_kept(by), _idx.live_by[by].ids.set_item(run, True))
    )


def _live_out(run: nu.StrArg) -> nu.Nu:
    """A top-level Run out of the live sets: ``live``, its node's and its asker's. Bare."""
    row = _rows[run]
    node = nu.Str(row.node)
    by = nu.Str(row.by.fallback(""))
    return (
        _idx.live.del_item(run, missing_ok=True)
        >> _idx.live_by_node[node].ids.del_item(run, missing_ok=True)
        >> nu.IfDo(_by_kept(by), _idx.live_by[by].ids.del_item(run, missing_ok=True))
    )


def _fresh(row: nu.Nu, now: nu.Nu) -> nu.Nu:
    """What every new Run holds: pending, no attempt, no token, empty rings and children sets. Bare."""
    return (
        row.created_at.set(now)
        >> row.state.set(STATE_PENDING)
        >> row.attempt.set("")
        >> row.token.set("")
        >> row.attempts.set([])
        >> row.children.set(nu.Dict.create())
        >> row.live_children.set(nu.Dict.create())
        >> row.failed_children.set(nu.Dict.create())
    )


# --- asking ------------------------------------------------------------------------


def add(
    cell: Cell,
    *,
    env: nu.DictArg[str, object] | Unset = UNSET,
    by: nu.StrArg = "",
    into: nu.Ref | Unset = UNSET,
) -> nu.Nu:
    """Ask the kernel for a run of a cell or a plane: a Ticket and its top-level Run, pending. Starts nothing.

    One commit, one minted id for both: the Ticket (the entry, the node's
    ``prog_version`` now, ``requested_at``), the Run (its entry, ``root``
    its own id, by, env, ``manager="kernel"``, ``state="pending"``, empty
    children sets), its place in the node's history, and the live
    indexes (``live``, what the dispatcher follows, ``live_by_node`` and
    ``live_by``). Cost: O(links * depth) to check the node is live, about
    20 keys written.

    Args:
        cell: What to run: the entry it reaches (``Cell.from_id(id)``: the
            node's canonical one).
        env: A plain dict, like environment variables, read by selector entries
            (``{"web": {"sid": sid, "slot": slot, "plane": plane}}``). Picklable data only.
            Absent: an empty one.
        by: Who asked, eg ``nav``, ``init``.
        into: A ref set to the new Run's id in the same commit.

    Raises:
        Missing: No node there.
        Removed: It is removed.
        Refused: Root: its prog is a noop and it does not run.
    """
    held = nu.Dict.create() if env is UNSET else env

    def checked(at: nu.ObjectRef) -> nu.Nu:
        pair = nu.List(at)
        parent, node = nu.Str(pair[0]), nu.Str(pair[1])

        def write(rid: nu.ObjectRef, now: nu.ObjectRef) -> nu.Nu:
            r = nu.Str(rid)
            row = _rows[r]
            ticket = Space.tickets[r]
            version = Space.nodes[node].prog_version.fallback(0)
            writes = (
                ticket.parent.set(parent)
                >> ticket.node.set(node)
                >> ticket.version.set(version)
                >> ticket.requested_at.set(now)
                >> row.parent.set(parent)
                >> row.node.set(node)
                >> row.parent_run.set("")
                >> row.root.set(r)
                >> row.by.set(by)
                >> row.env.set(held)
                >> row.manager.set(MANAGER_KERNEL)
                >> _fresh(row, now)
                >> _idx.history[node].ids.set_item(r, True)
                >> _live_in(r)
            )
            return writes if into is UNSET else writes >> into.set(r)

        return (
            nu.Reject(node == ROOT, "root does not run: its prog is a noop", exc_cls=Refused)
            >> node_live(node)
            >> nu.let(write, rid=MintId("r"), now=nustd.time.time())
        )

    return nu.let(checked, at=cell.where)


def child_of(parent_run: nu.StrArg, cell: nu.StrArg) -> nu.Str:
    """The child Run of ``cell`` under ``parent_run``, ``""`` for none. A read: one point read."""
    kids = _rows[parent_run].children
    return nu.Str(nu.If(kids.exists(), kids.get_item(cell, ""), ""))


def ensure_child(parent_run: nu.StrArg, cell: nu.StrArg, *, into: nu.Ref) -> nu.Nu:
    """The child Run of ``cell`` under ``parent_run``, made with its index entry when there is none.

    ``into`` is set to its id either way. A new one is pending, no
    attempt, no token: ``parent`` the parent Run's node, ``node`` the
    cell, ``root`` the parent's root, ``manager="prog"``. The index entry
    ``children[cell]`` is never re-pointed, so a cell removed and added
    back keeps its Run. Does not check the parent's state: a record harms
    nothing, :func:`begin` refuses under a parent that is not running. Two
    racing callers retry: one makes it, the other finds it. Cost: O(1),
    one read, about 14 keys on a make.

    Raises:
        Missing: No Run ``parent_run``.
    """
    up = _rows[parent_run]

    def make(rid: nu.ObjectRef, now: nu.ObjectRef) -> nu.Nu:
        r = nu.Str(rid)
        row = _rows[r]
        return (
            row.parent.set(up.node)
            >> row.node.set(cell)
            >> row.parent_run.set(parent_run)
            >> row.root.set(up.root)
            >> row.manager.set(MANAGER_PROG)
            >> _fresh(row, now)
            >> up.children.set_item(cell, r)
            >> into.set(r)
        )

    def found(held: nu.ObjectRef) -> nu.Nu:
        r = nu.Str(held)
        made = nu.let(make, rid=MintId("r"), now=nustd.time.time())
        return nu.IfDo(r != "", into.set(r), made)

    return row_known(_rows, parent_run, "run") >> nu.let(found, held=child_of(parent_run, cell))


# --- observed -------------------------------------------------------------------------


def start(run: nu.StrArg, *, carrier: nu.DictArg[str, object] | Unset = UNSET) -> nu.Nu:
    """Observed, by whoever placed the Run: the carrier it is up on, an empty one when absent.

    The dispatcher at top level, a placement in its own process for a
    child. Overwrites: a Run hosted again by a later kernel gets its new
    carrier. A child's ``ended`` is no bar: its manager begins it again.
    Cost: O(1), 1 key.

    Raises:
        Missing: No Run with that id.
        Ended: A top-level Run that ended (revoked meanwhile, say).
    """
    held = nu.Dict.create() if carrier is UNSET else carrier
    over = _top(run).and_(_state(run) == STATE_ENDED)
    return (
        row_known(_rows, run, "run")
        >> nu.Reject(over, "run ", run, " already ended", exc_cls=Ended)
        >> _rows[run].carrier.set(held)
    )


def begin(run: nu.StrArg, *, version: nu.IntArg, ran: nu.StrArg, into: nu.Ref) -> nu.Nu:
    """A new attempt of the Run, by its body: the attempt's facts reset, ``running``.

    Sets ``into`` to the minted attempt id, or ``""`` with nothing written
    when no attempt may begin: the Run has no row, is ``ended`` at top
    level, is stopped, or its parent is not ``running``. A child goes into
    its parent's ``live_children`` and out of its ``failed_children``.
    Keeps the control (``token``, ``stopped_at``) and the past attempts.
    One commit. Cost: O(1), about 14 keys.

    Args:
        run: The Run.
        version: The node's ``prog_version`` it loads.
        ran: The restart token it begins under.
        into: A ref set to the attempt id, or ``""``.
    """
    row = _rows[run]
    up = nu.Str(row.parent_run.fallback(""))
    cell = nu.Str(row.node)
    refused = (
        (_top(run).and_(_state(run) == STATE_ENDED))
        .or_(row.stopped_at.exists())
        .or_(_parent_running(run).not_())
    )

    def write(minted: nu.ObjectRef, now: nu.ObjectRef) -> nu.Nu:
        attempt = nu.Str(minted)
        child = _rows[up]
        listed = child.live_children.set_item(cell, True) >> child.failed_children.del_item(
            cell, missing_ok=True
        )
        return (
            row.attempt.set(attempt)
            >> row.version.set(version)
            >> row.ran.set(ran)
            >> row.state.set(STATE_RUNNING)
            >> row.started_at.set(now)
            >> row.out.set([])
            >> row.exit.erase()
            >> row.error.erase()
            >> row.ended_at.erase()
            >> row.interrupt_at.erase()
            >> nu.IfDo(up != "", listed)
            >> into.set(attempt)
        )

    began = nu.let(write, minted=MintId("a"), now=nustd.time.time())
    return nu.IfDo(_rows.contains(run).and_(refused.not_()), began, into.set(""))


def _close(
    run: nu.StrArg,
    attempt: nu.StrArg,
    started: nu.FloatArg,
    ran: nu.StrArg,
    exit: nu.StrArg,
    error: nu.StrArg,
) -> nu.Nu:
    """An attempt's end: its facts, a ring entry, the parent's sets, the Run's state. Bare.

    ``pending`` when the token moved past ``ran`` (a restart replaced it),
    else ``ended``; a top-level Run going ``ended`` leaves the live indexes.
    """
    row = _rows[run]
    up = nu.Str(row.parent_run.fallback(""))
    cell = nu.Str(row.node)
    wanted = row.token.fallback("") != ran

    def write(now: nu.ObjectRef) -> nu.Nu:
        child = _rows[up]
        failed = (nu.Str(exit) == EXIT_FAILED).and_(_state(up) == STATE_RUNNING)
        listed = child.live_children.del_item(cell, missing_ok=True) >> nu.IfDo(
            failed, child.failed_children.set_item(cell, True)
        )
        ended = row.state.set(STATE_ENDED) >> nu.IfDo(up == "", _live_out(run))
        return (
            row.exit.set(exit)
            >> row.error.set(error)
            >> row.ended_at.set(now)
            >> row.attempts.append(nu.List.of(attempt, started, now, exit))
            >> nu.IfDo(up != "", listed)
            >> nu.IfDo(wanted, row.state.set(STATE_PENDING), ended)
        )

    return nu.let(write, now=nustd.time.time())


def _running(run: nu.StrArg) -> nu.Bool:
    """Whether the Run has a row and a live attempt. Two point reads."""
    return nu.Bool(nu.If(_rows.contains(run), _state(run) == STATE_RUNNING, False))


def end(run: nu.StrArg, attempt: nu.StrArg, exit: nu.StrArg, error: nu.StrArg = "") -> nu.Nu:
    """Observed, by the attempt's body: the attempt is over. ``exit``, ``error``, ``ended_at``.

    Only the attempt named and only while it is live: a replaced attempt,
    or one ended already (its Run killed, say), writes nothing, so a late
    end never lands on a newer one. One commit: the facts, a ring entry,
    out of the parent's ``live_children``, into its ``failed_children`` on
    ``failed`` under a running parent. Then the state: ``pending`` when a
    restart moved the token since it began, else ``ended`` (a top-level
    Run leaves the live indexes). No exit precedence: an ``ok`` end stays
    ``ok`` whatever its children did. Cost: O(1), about 8 keys.

    Raises:
        Refused: An exit none of :data:`~nuspace.shapes.run.EXITS`.
    """
    row = _rows[run]
    mine = _running(run).and_(row.attempt.fallback("") == attempt)
    closed = _close(run, attempt, row.started_at.fallback(0.0), row.ran.fallback(""), exit, error)
    return exit_known(exit) >> nu.IfDo(mine, closed)


def settle(
    run: nu.StrArg,
    *,
    version: nu.IntArg,
    ran: nu.StrArg,
    exit: nu.StrArg,
    error: nu.StrArg = "",
) -> nu.Nu:
    """End whatever attempt of the Run is live, or record one that never began, with ``exit``.

    What a placement that lost its body writes (its process died before or
    under ``cell_body``), and what an ending ancestor writes for a live
    descendant: a live attempt ends with ``exit`` as :func:`end` has it; a
    Run with no attempt for ``version`` and ``ran`` gets one, ended (a ring
    entry too), so whoever waits on it sees it over. An attempt that ended
    already is kept. Cost: O(1), about 12 keys.

    Raises:
        Refused: An exit none of :data:`~nuspace.shapes.run.EXITS`.
    """
    row = _rows[run]
    current = (
        (row.attempt.fallback("") != "")
        .and_(row.version.fallback(-1) == version)
        .and_(row.ran.fallback("") == ran)
    )
    live = end(run, row.attempt.fallback(""), exit, error)

    def fresh(minted: nu.ObjectRef, now: nu.ObjectRef) -> nu.Nu:
        attempt = nu.Str(minted)
        return (
            row.attempt.set(attempt)
            >> row.version.set(version)
            >> row.ran.set(ran)
            >> row.started_at.set(now)
            >> row.out.set([])
            >> row.interrupt_at.erase()
            >> _close(run, attempt, now, ran, exit, error)
        )

    recorded = nu.let(fresh, minted=MintId("a"), now=nustd.time.time())
    return (
        exit_known(exit)
        >> row_known(_rows, run, "run")
        >> nu.IfDo(_running(run), live, nu.IfDo(current.not_(), recorded))
    )


# --- control ------------------------------------------------------------------------


def _revoked(run: nu.StrArg) -> nu.Nu:
    """A pending Run ended ``revoked``, no ring entry: no attempt ran. Bare: the caller checked it is pending."""
    row = _rows[run]
    return (
        row.exit.set(EXIT_REVOKED)
        >> row.error.set("")
        >> row.ended_at.set(nustd.time.time())
        >> row.state.set(STATE_ENDED)
        >> nu.IfDo(_top(run), _live_out(run))
    )


def _kill_by(run: nu.StrArg, when: nu.Nu) -> nu.Nu:
    """Set ``kill_at`` to ``when``, or keep an earlier one: the earliest wins."""
    kill_at = _rows[run].kill_at
    earlier = kill_at.exists().and_(kill_at <= when)
    return kill_at.set(nu.If(earlier, kill_at, when))


def interrupt(run: nu.StrArg) -> nu.Nu:
    """Ask the current attempt to leave, cooperatively: ``interrupt_at = now``. The prog cleans up.

    Its body and every live Run below it watch for this and leave; it ends
    ``interrupted`` and the Run ``ended``. A repeat is a newer time. A
    no-op on a Run that is not ``running``. Cost: O(1), 1 key.

    Raises:
        Missing: No Run with that id.
    """
    asked = _rows[run].interrupt_at.set(nustd.time.time())
    return row_known(_rows, run, "run") >> nu.IfDo(_state(run) == STATE_RUNNING, asked)


def stop(run: nu.StrArg, *, grace: nu.FloatArg = STOP_GRACE) -> nu.Nu:
    """Stop the Run: ``stopped_at = now``, kept until a :func:`restart`. Its attempt ends cooperatively.

    At top level also ``kill_at = now + grace`` (an earlier one stays): the
    kernel kills it if it is still running then. A Run with no live attempt
    (``pending``) ends ``revoked`` at once. A stopped child is not begun
    again, removed and added back included, until a restart. A no-op on an
    ``ended`` Run. No op waits: :func:`wait` does, if the caller wants to.
    Cost: O(1), 2 to 5 keys.

    Raises:
        Missing: No Run with that id.
    """
    row = _rows[run]

    def asked(now: nu.ObjectRef) -> nu.Nu:
        running = nu.IfDo(_top(run), _kill_by(run, nu.Float(now) + grace))
        return row.stopped_at.init(now) >> nu.IfDo(
            _state(run) == STATE_PENDING, _revoked(run), running
        )

    going = nu.IfDo(_state(run) != STATE_ENDED, nu.let(asked, now=nustd.time.time()))
    return row_known(_rows, run, "run") >> going


def kill(run: nu.StrArg) -> nu.Nu:
    """Ask the kernel to kill a top-level Run now: ``kill_at = now``, or an earlier one kept.

    Not cooperative: once ``kill_at`` has passed the dispatcher ends it and
    every Run below it ``killed`` and kills its carrier. A pending Run ends
    ``revoked`` now. A no-op on an ``ended`` Run. Only the kernel kills: a
    child is stopped by its manager, never killed. Cost: O(1), 1 key.

    Raises:
        Missing: No Run with that id.
        Refused: A child Run.
    """
    killed = nu.let(lambda now: _kill_by(run, now), now=nustd.time.time())
    asked = nu.IfDo(_state(run) == STATE_PENDING, _revoked(run), killed)
    why = " is a child: only a top-level run is killed, stop it"
    return (
        row_known(_rows, run, "run")
        >> nu.Reject(_top(run).not_(), "run ", run, why, exc_cls=Refused)
        >> nu.IfDo(_state(run) != STATE_ENDED, asked)
    )


def restart(run: nu.StrArg) -> nu.Nu:
    """Run it again, a new attempt on the same Run: a new restart token, the stop cleared.

    Its manager is keyed by the token, so it cancels the current attempt,
    if any (it ends ``interrupted`` and the Run stays ``pending``), and
    begins a new one: the dispatcher at top level, the parent's reconcile
    for a child. At top level ``kill_at`` is cleared too. An ``ended`` Run
    goes ``pending``; at top level it enters the live indexes again
    (history unchanged: no new record). On a child that has no Run yet the
    caller ensures one in the same commit::

        atomic(run.ensure_child(parent_run, cell, into=ref) >> run.restart(ref))

    Cost: O(1), 3 to 7 keys.

    Raises:
        Missing: No Run with that id.
    """
    row = _rows[run]
    again = row.state.set(STATE_PENDING) >> nu.IfDo(_top(run), _live_in(run))
    return (
        row_known(_rows, run, "run")
        >> row.token.set(MintId("t"))
        >> row.stopped_at.erase()
        >> nu.IfDo(_top(run), row.kill_at.erase())
        >> nu.IfDo(_state(run) == STATE_ENDED, again)
    )


def wait(run: nu.StrArg) -> nu.Nu:
    """Return once the Run is ``ended``. At once when it already is.

    A restart in flight passes through ``pending``, never ``ended``, so a
    wait spans restarts. A level watch on ``state``. Bracket it with
    ``nuspace.bracketed``, never ``nuspace.atomic``: a snapshot held over
    the wait would never see the end. Cost: O(1), one subscription and one
    read per wake.

    Raises:
        Missing: No Run with that id.
    """
    row = _rows[run]
    return row_known(_rows, run, "run") >> nu.WaitUntil(
        row.state.on_change(), row.state == STATE_ENDED
    )


# --- top-level reads ----------------------------------------------------------------


def any_live(cell: nu.StrArg) -> nu.Bool:
    """Whether the node has a live top-level Run (asked for and not ended). A read: about 3 reads.

    Raises:
        Missing: No node with that id.
    """

    def read(node: nu.ObjectRef) -> nu.Nu:
        ids = _idx.live_by_node[node].ids
        has = nu.If(ids.exists(), nu.Bool(nu.Not(ids)).not_(), False)
        return nu.Require(
            Space.nodes.contains(node), has, nu.Str("no cell ") + node, exc_cls=Missing
        )

    return nu.Bool(nu.let(read, node=cell))


def live_of(cell: nu.StrArg) -> nu.Nu:
    """The node's live top-level Runs' ids, as a list. A read."""
    return keys_of(_idx.live_by_node[cell].ids)


def live_by(by: nu.StrArg) -> nu.List:
    """The live top-level Runs one asker added (``by``, eg ``nav``), as a list. A read: O(those Runs).

    ``""`` is no asker: Runs added with no ``by`` are not kept here.

    What an asker sweeping its own Runs reads, never every live Run.
    """
    return keys_of(_idx.live_by[by].ids)


def on_live_change(*, cell: nu.StrArg | Unset = UNSET) -> nu.Nu:
    """A watch: a top-level Run entered or left the live set. One kv subscription.

    Every node's Runs, or one node's with ``cell``. Never raises.
    """
    if cell is UNSET:
        return _idx.live.on_change()
    return _idx.live_by_node[cell].ids.on_change()
