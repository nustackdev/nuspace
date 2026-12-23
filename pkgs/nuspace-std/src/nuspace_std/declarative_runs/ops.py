"""``nuspace.run``: the ops over ``Space.runs``, one per lifecycle slot.

A run is one kernel-dispatched execution of a cell: ``/.init``, a slot's
plane, a boot-list plane, an agent's cell. ``add`` writes ``created_at``,
``start`` ``started_at``, ``interrupt`` ``interrupt_at``, ``kill``
``kill_at``, ``end`` ``ended_at``; ``stop`` writes two. ``add``,
``interrupt``, ``kill`` and ``stop`` ask; ``start`` and ``end`` say what
happened (the dispatcher, the run's own body, whoever killed it). Calling
those by hand records a fact nobody saw.

A run asked for and not started yet is pending: ``stop`` or ``kill`` ends
it ``revoked`` at once, in the op's commit.

Declarative: nothing here starts or stops a process. The dispatcher
watches the records and the live indexes and makes them true. What a prog
does with its cells inside a run is :mod:`nuspace.ops.execs`.

Every op is a bare term the caller brackets (see :mod:`nuspace.ops`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.time
from nu.lang import UNSET, Unset
from nuspace.errors import Missing, Refused
from nuspace.shapes.node import ROOT
from nuspace.shapes.run import (
    EXIT_FAILED,
    EXIT_INTERRUPTED,
    EXIT_OK,
    EXIT_REVOKED,
)
from nuspace.shapes.space import Space
from nuspace.utils import MintId, keys_of
from nuspace.utils.checks import exit_known, node_live, not_ended, row_known
from nuspace.utils.tree import chain_through


if TYPE_CHECKING:
    from nuspace.cell import Cell


__all__ = [
    "STOP_GRACE",
    "add",
    "any_live",
    "end",
    "interrupt",
    "kill",
    "live_by",
    "on_live_change",
    "start",
    "stop",
    "wait",
]


#: How long ``stop`` gives a run after its interrupt before its kill falls due, in seconds.
STOP_GRACE = 10.0

_idx = Space.run_indexes


def chain_term(cell: Cell) -> nu.List:
    """The chain a run of ``cell`` carries: through the entry it reaches (``@id``: the canonical one)."""
    return nu.List(nu.let(lambda at: chain_through(nu.List(at)[0], nu.List(at)[1]), at=cell.where))


def add(
    cell: Cell,
    *,
    env: nu.DictArg[str, object] | Unset = UNSET,
    by: nu.StrArg = "",
    into: nu.Ref | Unset = UNSET,
) -> nu.Nu:
    """Ask for a run of a cell or a plane: a new pending run record. Starts nothing.

    One commit: the row (its chain, the node's ``prog_version`` now, by,
    env, created_at), its empty exec sheet, its place in the node's
    history, and the live indexes (``live``, what the dispatcher follows,
    ``live_by_node`` and ``live_by``). Cost: O(depth) to resolve the chain, about
    12 keys written.

    Args:
        cell: What to run: the chain through the entry it reaches
            (``Cell.from_id(id)``: the node's canonical one).
        env: A plain dict, like environment variables, read by selector entries
            (``{"web": {"sid": sid, "slot": slot, "plane": plane}}``). Picklable data only.
            Absent: an empty one.
        by: Who asked, eg ``nav``, ``init``.
        into: A ref set to the new run's id in the same commit.

    Raises:
        Missing: No node at that chain.
        Removed: It is removed (its chain passes a stamp).
        Refused: Root: its prog is a noop and it does not run.
    """
    held = nu.Dict.create() if env is UNSET else env

    def checked(chain: nu.ObjectRef) -> nu.Nu:
        ids = nu.List(chain)
        node = nu.Str(ids[-1])

        def write(rid: nu.ObjectRef) -> nu.Nu:
            r = nu.Str(rid)
            row = Space.runs[r]
            sheet = Space.execs[r]
            writes = (
                row.cell.set(ids)
                >> row.version.set(Space.nodes[node].prog_version.fallback(0))
                >> row.by.set(by)
                >> row.env.set(held)
                >> row.created_at.set(nustd.time.time())
                >> sheet.cells.set(nu.Dict.create())
                >> sheet.live.set(nu.Dict.create())
                >> sheet.failed.set(nu.Dict.create())
                >> _idx.history[node].ids.set_item(r, True)
                >> _idx.live.set_item(r, True)
                >> _idx.live_by_node[node].ids.set_item(r, True)
                >> nu.IfDo(_by_kept(by), _idx.live_by[by].ids.set_item(r, True))
            )
            return writes if into is UNSET else writes >> into.set(r)

        return (
            nu.Reject(node == ROOT, "root does not run: its prog is a noop", exc_cls=Refused)
            >> node_live(node)
            >> nu.let(write, rid=MintId("r"))
        )

    return nu.let(checked, chain=chain_term(cell))


def _by_kept(by: nu.StrArg) -> nu.Bool:
    """Whether ``live_by`` keeps runs of ``by``: a named asker, in a space with the index. One point read.

    A run with no ``by`` is in no asker's set: nothing sweeps those.
    """
    return nu.Bool(nu.If(nu.Str(by) == "", False, _idx.live_by.exists()))


def _live_out(run: nu.StrArg) -> nu.Nu:
    """The run out of the live sets: ``live``, its node's and its asker's. Bare."""
    row = Space.runs[run]
    node = nu.Str(nu.List(row.cell)[-1])
    by = nu.Str(row.by.fallback(""))
    return (
        _idx.live.del_item(run, missing_ok=True)
        >> _idx.live_by_node[node].ids.del_item(run, missing_ok=True)
        >> nu.IfDo(_by_kept(by), _idx.live_by[by].ids.del_item(run, missing_ok=True))
    )


def start(run: nu.StrArg, *, carrier: nu.DictArg[str, object] | Unset = UNSET) -> nu.Nu:
    """Observed, by the dispatcher: the run is up on ``carrier``, an empty one when absent. ``started_at`` once, the handle.

    Cost: O(1), 2 keys.

    Raises:
        Missing: No run with that id.
        Ended: It already ended (revoked meanwhile, say).
    """
    rows = Space.runs
    row = rows[run]
    held = nu.Dict.create() if carrier is UNSET else carrier
    return (
        not_ended(rows, run, "run")
        >> row.started_at.init(nustd.time.time())
        >> row.carrier.set(held)
    )


def _unless_ended(run: nu.StrArg, write: nu.Nu) -> nu.Nu:
    """``write`` on a known run, a no-op on one that ended: a race that harms nothing."""
    rows = Space.runs
    return row_known(rows, run, "run") >> nu.IfDo(rows[run].ended_at.exists().not_(), write)


def _revoked(run: nu.StrArg) -> nu.Nu:
    """A pending run ended ``revoked``. Bare: the caller checked it is pending."""
    row = Space.runs[run]
    return (
        row.exit.set(EXIT_REVOKED)
        >> row.error.set("")
        >> row.ended_at.set(nustd.time.time())
        >> _live_out(run)
    )


def _ending(run: nu.StrArg, write: nu.Nu) -> nu.Nu:
    """``write`` on a started run, ``revoked`` on a pending one, nothing on one that ended."""
    pending = Space.runs[run].started_at.exists().not_()
    return _unless_ended(run, nu.IfDo(pending, _revoked(run), write))


def _kill_by(run: nu.StrArg, when: nu.Nu) -> nu.Nu:
    """Set ``kill_at`` to ``when``, or keep an earlier one: the earliest wins."""
    kill_at = Space.runs[run].kill_at
    earlier = kill_at.exists().and_(kill_at <= when)
    return kill_at.set(nu.If(earlier, kill_at, when))


def interrupt(run: nu.StrArg) -> nu.Nu:
    """Ask the run to stop, cooperatively: ``interrupt_at = now``. The prog cleans up.

    Its body and every exec started in it before now watch for this and
    leave. A repeat is a newer time. A no-op on a run that ended. Cost:
    O(1), 1 key.

    Raises:
        Missing: No run with that id.
    """
    at = Space.runs[run].interrupt_at
    return _unless_ended(run, at.set(nustd.time.time()))


def kill(run: nu.StrArg) -> nu.Nu:
    """Ask the dispatcher to kill the run now: ``kill_at = now``, or an earlier one kept.

    Not cooperative: once ``kill_at`` has passed the dispatcher tears the
    run down and writes its end. A pending run ends ``revoked`` now. A
    no-op on a run that ended. Cost: O(1), 1 key.

    Raises:
        Missing: No run with that id.
    """
    asked = nu.let(lambda now: _kill_by(run, now), now=nustd.time.time())
    return _ending(run, asked)


def stop(run: nu.StrArg, *, grace: nu.FloatArg = STOP_GRACE) -> nu.Nu:
    """Interrupt now, kill later if still running: ``interrupt_at = now``, ``kill_at = now + grace``.

    An earlier ``kill_at`` stays. A pending run ends ``revoked`` now. No op
    waits: :func:`wait` does, if the caller wants to. A no-op on a run that
    ended. Cost: O(1), 2 keys.

    Raises:
        Missing: No run with that id.
    """
    at = Space.runs[run].interrupt_at

    def asked(now: nu.ObjectRef) -> nu.Nu:
        return at.set(now) >> _kill_by(run, nu.Float(now) + grace)

    return _ending(run, nu.let(asked, now=nustd.time.time()))


def wait(run: nu.StrArg) -> nu.Nu:
    """Return once the store says the run ended. At once when it already has.

    A level watch on the run's ``ended_at``, written in the commit that
    ends it. Bracket it with ``nuspace.bracketed``, never ``nuspace.atomic``: a
    snapshot held over the wait would never see the end. Cost: O(1), one
    subscription and one read per wake.

    Raises:
        Missing: No run with that id.
    """
    rows = Space.runs
    row = rows[run]
    return row_known(rows, run, "run") >> nu.WaitUntil(
        row.ended_at.on_change(), row.ended_at.exists()
    )


def failed_any(run: nu.StrArg) -> nu.Bool:
    """Whether an exec's latest attempt in the run failed. A read: one seek."""
    failed = Space.execs[run].failed
    return nu.Bool(nu.If(failed.exists(), nu.Bool(nu.Not(failed)).not_(), False))


def end(run: nu.StrArg, exit: nu.StrArg, error: nu.StrArg = "") -> nu.Nu:
    """Observed: the run is over. Writes ``ended_at``, ``exit``, ``error``; out of the live sets.

    Exit precedence as a plane run's: an ``ok`` or ``interrupted`` exit is
    written ``failed`` when an exec's latest attempt in the run failed, so
    a policy restarting failed runs sees the failure; ``killed`` stays.
    The execs are left as they are: :func:`nuspace.kernel.records.end_run`
    ends what is still live with the run. Cost: O(1), about 6 keys.

    Args:
        run: The run.
        exit: How it ended, one of :data:`~nuspace.shapes.run.EXITS`.
        error: Why it failed, ``""`` for none.

    Raises:
        Missing: No run with that id.
        Ended: It already ended: ending twice is a driver bug.
        Refused: An exit none of ``EXITS``.
    """
    rows = Space.runs
    row = rows[run]
    softer = (nu.Str(exit) == EXIT_OK).or_(nu.Str(exit) == EXIT_INTERRUPTED)
    told = nu.If(softer.and_(failed_any(run)), EXIT_FAILED, exit)
    return (
        exit_known(exit)
        >> not_ended(rows, run, "run")
        >> row.exit.set(told)
        >> row.error.set(error)
        >> row.ended_at.set(nustd.time.time())
        >> _live_out(run)
    )


def any_live(cell: nu.StrArg) -> nu.Bool:
    """Whether the node has a live run (asked for and not ended). A read: about 3 reads.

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
    """The node's live runs' ids, as a list. A read."""
    return keys_of(_idx.live_by_node[cell].ids)


def live_by(by: nu.StrArg) -> nu.List:
    """The live runs one asker added (``by``, eg ``nav``), as a list. A read: O(those runs).

    ``""`` is no asker: runs added with no ``by`` are not kept here.

    What an asker sweeping its own runs reads, never every live run.
    """
    return keys_of(_idx.live_by[by].ids)


def on_live_change(*, cell: nu.StrArg | Unset = UNSET) -> nu.Nu:
    """A watch: a run was added to or ended out of the live set. One kv subscription.

    Every node's runs, or one node's with ``cell``. Never raises.
    """
    if cell is UNSET:
        return _idx.live.on_change()
    return _idx.live_by_node[cell].ids.on_change()
