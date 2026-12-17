"""The dispatcher: one arm per live top-level Run, each hosted on a carrier of the kernel's pool.

The ops write what is wanted (``run.add``, ``restart``, ``stop``,
``kill_at``); the dispatcher hosts top-level Runs and makes the rest
true. It knows nothing of depth, backends or run modes: an attempt is one
``cell_body`` of the node the Run names, the node's prog decides what runs
inside it and where (its children are its own Runs, its prog their
manager). It follows ``run_indexes.live`` per Run. An arm, for Run ``r``::

    unless r ended: a carrier launched from the kernel's mp pool (a warm spare when there is one)
    one commit: r's carrier recorded, unless r ended (revoked) meanwhile; an
                attempt an earlier arm left running ended (cancelled, so r
                stays pending, or interrupted when it was asked to leave)
    race
      host      cell_body(r) teleported to the carrier, keyed by r's restart
                token: a restart cancels the attempt where it stood and
                begins a new one on the same Run and carrier. Over once r
                ended. A carrier lost under it ends r failed; an attempt
                back without its end, failed too
      due       once kill_at has passed: r and every live Run below it
                ended killed, then the carrier killed (its process group,
                and every carrier below it with it)
      chain     an entry or a node's parents along r's chain changed: the
                chain is derived from r's entry ``(parent, node)``, never
                stored. Its own node transferred: ``Run.parent`` rewritten.
                The chain moved (that, or a transfer above): the token
                bumped, so the host restarts it in place. An entry along
                it stamped: r stopped once
    finally: the carrier let go (stop, shielded)

Only the kernel kills, and whoever kills a Run writes its end. Interrupt
and stop are cooperative and need no arm: every body watches the store.

The loop follows each Run by its id (:func:`loop`). A Run whose add
notification is lost (rare: a redis reconnect, a publisher overflow) is not
hosted until the next kernel start; that is accepted. One dispatcher runs
per space (the kernel lock) and a Run's arms never overlap: a fresh arm
waits for the one before it to unwind, so an arm cancelled while its Run is
live lets its carrier go and the next arm hosts the Run again. An ended Run
restarted enters ``live`` again and gets a fresh arm. Every flow inside an
arm is level and opts in to the standard re-checks (``nu.RECHECK_AFTER``,
``nu.RECHECK_EVERY``): a missed notification would leave a Run unkilled or
unstopped. An arm catches its own raise: it is reported on stdout and ends
that Run ``failed`` with the error text (unless it ended already), its
carrier still let go, and nothing else dies.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.time
from nuspace import ops
from nuspace.ops.brackets import atomic
from nuspace.selector import bound as _selectors_bound
from nuspace.shapes import (
    EXIT_CANCELLED,
    EXIT_FAILED,
    EXIT_INTERRUPTED,
    EXIT_KILLED,
    STATE_ENDED,
    STATE_RUNNING,
    Space,
)
from nuspace.utils import MintId, keys_of
from nuspace.utils.policies import report
from nuspace.utils.tree import chain_through, parent_of, stamped
from nuspace.utils.watch import follow_chain
from nustd.pool import CarrierGone
from nustd.pool.pools import mp

from .body import cell_body
from .records import end_run, error_text


if TYPE_CHECKING:
    from collections.abc import Callable

    from nuspace.selector import Entry


__all__ = ["POOL", "UNENDED", "bound", "loop", "lost_text"]


#: The kernel's pool: the assembly's mp pool, its carriers holding the stores.
POOL = mp.Pool()

_live = Space.run_indexes.live

#: The standard re-check schedule every fold here opts in to.
_RECHECK = {"after": nu.RECHECK_AFTER, "every": nu.RECHECK_EVERY}

#: An attempt whose body came back without writing its end.
UNENDED = "Run's body returned without writing its end"


def lost_text(err: nu.Nu) -> nu.Str:
    """Why a carrier lost its body, as text: ``Worker exited: <code>`` for a process gone, else the error.

    ``err`` is what a ``TryCatch`` catch reads. The dispatcher ends a
    top-level Run with it, a prog's placement a child Run.
    """
    exc = nu.GetAttr(err, "exception", None)
    gone = "Worker exited: " + nu.Str(nu.ToStr(nu.GetAttr(exc, "exitcode", None)))
    return nu.Str(nu.If(nu.IsInstance(exc, CarrierGone), gone, error_text(err)))


# --- containment -----------------------------------------------------------------


def _contained(
    arm: nu.Nu, fail: Callable[[nu.StrArg], nu.Nu], name: nu.StrArg, id: nu.StrArg
) -> nu.Nu:
    """``arm``, a raise out of it reported, then ``fail`` given the error text to write the end."""
    return nu.TryCatch(
        arm,
        catch=lambda err: (
            report(name, id, error_text(err))
            >> nu.TryCatch(
                nu.let(lambda why: fail(why), why=error_text(err)),
                catch=lambda again: report(name, id, error_text(again)),
            )
        ),
    )


# --- the race ------------------------------------------------------------------------


def _chain_of(run: nu.Str) -> nu.List:
    """The chain through the Run's entry: its ``parent``'s chain, then its node. O(depth) reads."""
    row = Space.runs[run]
    return chain_through(row.parent, row.node)


def _attempts(run: nu.Str, env: nu.Nu) -> nu.Nu:
    """The Run's attempts on this carrier, one ``cell_body`` per restart token, until it ended.

    Keyed by ``Run.token``: a restart (or a move, :func:`_chain`) cancels
    the attempt where it stood (its body ends it interrupted, the Run
    stays ``pending``) and begins a new one here, on the same Run. Each
    attempt reads the chain and the prog version as they are when it
    begins. An attempt back with its Run still running under its token
    wrote no end: it ends failed.
    """
    row = Space.runs[run]
    over = row.state.fallback("") == STATE_ENDED

    def attempt(token: nu.Nu) -> nu.Nu:
        ran = nu.Str(token)
        version = atomic(Space.nodes[nu.Str(row.node)].prog_version.fallback(0))
        body = cell_body(atomic(_chain_of(run)), run=run, env=env, version=version, ran=ran)
        stuck = (row.state.fallback("") == STATE_RUNNING).and_(row.ran.fallback("") == ran)
        unended = atomic(nu.IfDo(stuck, end_run(run, EXIT_FAILED, UNENDED)))
        return nu.IfDo(atomic(over.not_()), body >> unended)

    held = nu.ReconcileLatest(
        atomic(row.token.fallback("")), atomic(row.token.on_change()), attempt, **_RECHECK
    )
    ended = nu.WaitUntil(atomic(row.state.on_change()), atomic(over), **_RECHECK)
    return nu.Race(held, ended)


def _run_body(run: nu.ObjectRef, env: nu.ObjectRef) -> nu.Nu:
    """The Run's attempts on its carrier, over the values the teleport ships."""
    return _attempts(nu.Str(run), env)


def _host(run: nu.Str, carrier: nu.Nu) -> nu.Nu:
    """The Run's attempts on its carrier, to its end. A carrier lost, or no end written, ends it failed."""
    row = Space.runs[run]

    def lost(err: nu.Nu) -> nu.Nu:
        return atomic(end_run(run, EXIT_FAILED, lost_text(err)))

    teleported = POOL.teleport(_run_body, carrier, run=run, env=atomic(row.env.fallback({})))
    # Still running: an attempt with no end. Pending is a restart of an ended
    # Run landing as this arm unwinds: the next arm hosts it.
    stuck = row.state.fallback("") == STATE_RUNNING
    unended = nu.IfDo(atomic(stuck), atomic(end_run(run, EXIT_FAILED, UNENDED)))
    return nu.TryCatch(teleported, catch=lost) >> unended


def _due(run: nu.Str, carrier: nu.Nu) -> nu.Nu:
    """Once ``kill_at`` has passed: the Run and every live Run below it ended killed, then its carrier killed.

    A ``kill_at`` moved earlier restarts the wait. Never returns: the
    host, its carrier gone, ends the race.
    """
    kill_at = Space.runs[run].kill_at

    def wait(at: nu.Nu) -> nu.Nu:
        left = nu.Float(at) - nustd.time.time()
        return nu.Delay(left) >> atomic(end_run(run, EXIT_KILLED)) >> POOL.kill(carrier)

    return nu.ReconcileLatest(atomic(kill_at), atomic(kill_at.on_change()), wait, **_RECHECK)


def _passes_stamp(chain: nu.Nu) -> nu.Bool:
    """Whether ``chain`` passes a stamped entry: a removal took it. A read: O(depth)."""
    ids = nu.List(chain)
    pairs = nu.Zip(ids[:-1], ids[1:])
    return nu.Bool(nu.AnyOf(nu.Map(pairs, lambda p: stamped(nu.Tuple(p)[0], nu.Tuple(p)[1]))))


class _Placed(nu.Shape):
    """The chain the arm last placed its Run's attempts under: a move is a chain unlike it."""

    chain = nu.ListRef.slot(str)


def _chain(run: nu.Str) -> nu.Nu:
    """Keep the Run on its entry: its parent fixed after its own transfer, restarted when its chain moves, stopped once it passes a stamp.

    Three passes a wake, each its own commit. Its own node transferred
    (the entry ``(parent, node)`` gone): ``Run.parent`` rewritten to the
    node's canonical parent. The chain moved since the arm placed it
    (that, or a transfer above): the restart token bumped, so the host
    begins a new attempt on the same Run under the new chain; a stopped
    Run is left to its stop. A stamped entry along it (a removal here or
    above): the Run stopped (interrupt now, kill after the stop grace).
    Woken by the Run's own chain only (each hop's entry, each node's
    parents, :func:`~nuspace.utils.watch.follow_chain`) and its stored
    ``parent``, never by a removal or a move elsewhere. Settles: a chain
    already right and a stop already asked write nothing. Never returns.
    O(depth) subscriptions, O(depth) reads a wake.
    """
    row = Space.runs[run]
    node = nu.Str(row.node)
    open_ = row.state.fallback("") != STATE_ENDED
    chain = _chain_of(run)
    moved_out = Space.entries[nu.Str(row.parent)].children.contains(node).not_()
    fixed = nu.IfDo(open_.and_(moved_out), row.parent.set(parent_of(node)))
    bump = nu.IfDo(row.stopped_at.exists().not_(), row.token.set(MintId("t")))
    restarted = nu.let(
        lambda now: nu.IfDo(
            open_.and_(nu.List(now) != _Placed.chain), bump >> _Placed.chain.set(now)
        ),
        now=chain,
    )
    stop = nu.IfDo(
        open_.and_(row.stopped_at.exists().not_()).and_(_passes_stamp(chain)), ops.run.stop(run)
    )
    passes = atomic(fixed) >> atomic(restarted) >> atomic(stop)
    followed = follow_chain(chain, passes, also=row.parent.on_change(), **_RECHECK)
    return nu.let(_Placed, followed, chain=atomic(chain))


# --- the arm ------------------------------------------------------------------------


def _recovered(run: nu.Str) -> nu.Nu:
    """An attempt an earlier arm left ``running`` (its carrier let go under it) ended before hosting. Bare.

    Asked to leave meanwhile (an interrupt or a stop): it ends
    ``interrupted`` and the Run ``ended``, as its body would have had it.
    Else it ends ``cancelled`` under a bumped token, so the Run stays
    ``pending`` and the host begins a new attempt on it. Either way every
    live Run below it ends with it. Nothing for a Run not ``running``.
    """
    row = Space.runs[run]
    stale = row.state.fallback("") == STATE_RUNNING
    asked = row.interrupt_at.exists().or_(row.stopped_at.exists())
    again = row.token.set(MintId("t")) >> end_run(run, EXIT_CANCELLED)
    return nu.IfDo(stale, nu.IfDo(asked, end_run(run, EXIT_INTERRUPTED), again))


def _hosted(run: nu.Str, carrier: nu.ObjectRef) -> nu.Nu:
    """A Run's life once its carrier is up: the carrier recorded, then the race, the carrier let go after."""
    row = Space.runs[run]
    handle = nu.Dict(carrier)
    open_ = row.state.fallback("") != STATE_ENDED
    started = atomic(nu.IfDo(open_, ops.run.start(run, carrier=handle) >> _recovered(run)))
    race = nu.Race(_host(run, handle), _due(run, handle), _chain(run))
    going = nu.IfDo(atomic(open_), race)
    return nu.TryCatch(started >> going, finally_=POOL.stop(handle))


def _arm(run: nu.Str) -> nu.Nu:
    """One Run's whole life in the dispatcher. Runs once per notice of the Run.

    It finishes once the Run has ended, or a notice of the Run ending
    restarts it, and the fresh arm finds it ended. Cancelled while the Run
    is live, it lets its carrier go, and the next arm for the Run hosts it
    again on a fresh carrier. A raise anywhere in it is reported and ends
    the Run ``failed`` with the error text, every live Run below it with it.
    """
    row = Space.runs[run]

    def failed(why: nu.StrArg) -> nu.Nu:
        return atomic(end_run(run, EXIT_FAILED, why))

    life = nu.let(lambda carrier: _hosted(run, carrier), carrier=POOL.launch())
    going = nu.IfDo(atomic(row.state.fallback("") != STATE_ENDED), life)
    return _contained(going, failed, "kernel run", run)


def loop() -> nu.Nu:
    """The dispatcher's loop: :func:`_arm` for every Run in ``live``. Never returns.

    One arm per Run, followed per id: a Run added to ``live`` (asked, or
    restarted after it ended) starts its arm, a Run ending out of it wakes
    its arm, which reads it ended and leaves. Subscribed first, then the
    Runs live already read, so a Run added meanwhile is not lost. A Run's
    add or end costs the same however many Runs are live. The arm re-reads
    the Run and acts on what holds: a notice is never history.

    No re-read of the live set after startup: a Run whose add notification
    is lost (rare: a redis reconnect, a publisher overflow) is not hosted
    until the next kernel start. That is accepted.

    Needs :func:`bound` around it, inside the stores and the kernel's mp
    pool, and reap run before it (``nuspace.kernel.reap``): it trusts the
    live indexes. The last step of :func:`~nuspace.kernel.driver`.
    """
    return nu.ReactLatestEach(
        atomic(_live.on_children_change(emit=lambda k: k[-1])),
        lambda r: _arm(nu.Str(r)),
        initial=atomic(keys_of(_live)),
    )


def bound(selectors: nu.ListArg[tuple[str, Entry]] | nu.TupleArg = ()) -> nu.Bind:
    """What the kernel needs bound around it: the selectors, in ``load``'s order. Inside the stores and the pool.

    The same selectors go into every carrier's context, where progs load
    (:func:`nuspace.selector.bound`): the assembly hands them to both.

    Args:
        selectors: ``(class, entry)`` pairs as
            :func:`nuspace.selector.ordered` gives them, or a term yielding
            them where the bracket opens.
    """
    return _selectors_bound(selectors)
