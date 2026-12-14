"""The dispatcher: one arm per live run, each hosted on a carrier of the kernel's pool.

The ops write what is wanted (``run.add``, ``interrupt_at``, ``kill_at``);
the dispatcher hosts top-level runs and makes the rest true. It knows
nothing of depth, backends or run modes: a run is one ``cell_body`` of the
node it names, the node's prog decides what runs inside it and where. It
follows ``run_indexes.live`` per run. An arm, for run ``r``::

    unless r ended: a carrier launched from the kernel's mp pool (a warm spare when there is one)
    one commit: r started on its carrier, unless r ended (revoked) meanwhile
    race
      host      cell_body(r's chain) teleported to the carrier, to its end;
                the body writes the run's end. A carrier lost under it ends
                the run failed; a body back without an end, failed too.
                Born again under the new chain when Run.cell moves
      due       once kill_at has passed: the run and its live execs ended
                killed, then the carrier killed (its process group, and
                every carrier below it with it)
      chain     an entry or a node's parents along r's chain changed:
                moved (a node transferred), Run.cell re-resolved (the
                node's chain as it stands, everything below kept), so the
                host restarts the body there; removed (an entry stamped),
                r stopped once (interrupt now, kill after the stop grace)
    finally: the carrier let go (stop, shielded)

Whoever kills a run writes its end. Interrupt is cooperative and needs no
arm: every body watches the store.

The loop follows each run by its id (:func:`loop`). A run whose add
notification is lost (rare: a redis reconnect, a publisher overflow) is not
hosted until the next kernel start; that is accepted. One dispatcher runs
per space (the kernel lock) and a run's arms never overlap: a fresh arm
waits for the one before it to unwind, so an arm cancelled while its run is
live lets its carrier go and the next arm hosts the run again. Every flow inside an arm is
level and opts in to the standard re-checks (``nu.RECHECK_AFTER``,
``nu.RECHECK_EVERY``): a missed notification would leave a run unkilled or
unstopped. An arm catches its own raise:
it is reported on stdout and ends that run ``failed`` with the error text
(unless it ended already), its carrier still let go, and nothing else dies.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.time
from nuspace import ops
from nuspace.ops.brackets import atomic
from nuspace.selector import bound as _selectors_bound
from nuspace.shapes import EXIT_FAILED, EXIT_KILLED, Space
from nuspace.utils import keys_of
from nuspace.utils.policies import report
from nuspace.utils.tree import chain_of, stamped
from nuspace.utils.watch import follow_chain
from nustd.functools import reduce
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

#: A run whose body came back without writing its end.
UNENDED = "Run's body returned without writing its end"


def lost_text(err: nu.Nu) -> nu.Str:
    """Why a carrier lost its body, as text: ``Worker exited: <code>`` for a process gone, else the error.

    ``err`` is what a ``TryCatch`` catch reads. The dispatcher ends a run
    with it, a prog's placement an exec.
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


def _restart_moved(run: nu.Str, chain: nu.Nu) -> nu.Nu:
    """Every exec of the run recorded under another chain, run again: its restart token bumped.

    What a body born again under a new chain does first, once the old one
    is drained: its cells start over there, and none counts as done from
    an attempt under the old chain. A stopped cell stays stopped. Nothing
    for a fresh run (no execs). Bare; O(the run's execs).
    """
    cells = Space.execs[run].cells

    def one(key: nu.Nu) -> nu.Nu:
        row = cells[nu.Str(key)]
        under = row.cell[: chain.len()] == chain
        moved = row.stopped_at.exists().not_().and_(under.not_())
        return nu.IfDo(moved, ops.execs.restart(run, nu.Str(key)))

    return nu.ForEachDo(keys_of(cells), one)


def _restarted(run: nu.Str, env: nu.Nu) -> nu.Nu:
    """The run's ``cell_body`` for the chain its record holds, born again when the chain moves.

    A transfer above the run's cell re-resolves ``Run.cell`` (:func:`_chain`):
    the body under the old chain is cancelled where it stood and drained
    (its execs end interrupted: their chain is broken), then a new one
    starts under the new chain, its cells restarted there
    (:func:`_restart_moved`), so its relative paths and its children's
    follow the cell. Over once the run has ended; a body back without an
    end ends it failed.
    """
    row = Space.runs[run]
    open_ = row.ended_at.exists().not_()
    unended = nu.IfDo(atomic(open_), atomic(end_run(run, EXIT_FAILED, UNENDED)))

    def body(key: nu.Nu) -> nu.Nu:
        chain = nu.Str(key).split("/")
        restarted = atomic(_restart_moved(run, chain))
        return nu.IfDo(atomic(open_), restarted >> cell_body(chain, run=run, env=env) >> unended)

    held = nu.ReconcileLatest(
        atomic(nu.Str("/").join(row.cell)), atomic(row.cell.on_change()), body, **_RECHECK
    )
    over = nu.WaitUntil(atomic(row.ended_at.on_change()), atomic(open_.not_()), **_RECHECK)
    return nu.Race(held, over)


def _run_body(run: nu.ObjectRef, env: nu.ObjectRef) -> nu.Nu:
    """The run's own body on its carrier, over the values the teleport ships."""
    return _restarted(nu.Str(run), env)


def _host(run: nu.Str, carrier: nu.Nu) -> nu.Nu:
    """The run's body on its carrier, to its end. A carrier lost, or no end written, ends it failed."""
    row = Space.runs[run]

    def lost(err: nu.Nu) -> nu.Nu:
        return atomic(end_run(run, EXIT_FAILED, lost_text(err)))

    teleported = POOL.teleport(_run_body, carrier, run=run, env=atomic(row.env.fallback({})))
    unended = nu.IfDo(
        atomic(row.ended_at.exists().not_()), atomic(end_run(run, EXIT_FAILED, UNENDED))
    )
    return nu.TryCatch(teleported, catch=lost) >> unended


def _due(run: nu.Str, carrier: nu.Nu) -> nu.Nu:
    """Once ``kill_at`` has passed: the run and its live execs ended killed, then its carrier killed.

    A ``kill_at`` moved earlier restarts the wait. Never returns: the
    host, its carrier gone, ends the race.
    """
    kill_at = Space.runs[run].kill_at

    def wait(at: nu.Nu) -> nu.Nu:
        left = nu.Float(at) - nustd.time.time()
        return nu.Delay(left) >> atomic(end_run(run, EXIT_KILLED)) >> POOL.kill(carrier)

    return nu.ReconcileLatest(atomic(kill_at), atomic(kill_at.on_change()), wait, **_RECHECK)


def _passes_stamp(run: nu.Str) -> nu.Bool:
    """Whether the run's chain passes a stamped entry: a removal took it. A read: O(depth)."""
    ids = nu.List(Space.runs[run].cell)
    pairs = nu.Zip(ids[:-1], ids[1:])
    return nu.Bool(nu.AnyOf(nu.Map(pairs, lambda p: stamped(nu.Tuple(p)[0], nu.Tuple(p)[1]))))


def _rechained(chain: nu.Nu) -> nu.List:
    """``chain`` re-resolved: from the top, each id under the last kept, else its canonical chain.

    An entry along it gone (transferred) is replaced by the node's chain as
    it stands now (a plane's one path); everything below stays. A stamped
    entry is still there: :func:`_chain` stops the run for it. O(depth) reads.
    """
    ids = nu.List(chain)

    def step(acc: nu.Nu, n: nu.Nu) -> nu.Nu:
        kept = nu.List(acc)
        node = nu.Str(n)
        under = Space.entries[nu.Str(kept[-1])].children.contains(node)
        return nu.If(under, kept + nu.List.of(node), chain_of(node))

    return nu.List(reduce(step, ids[1:], nu.List.of(ids[0])))


def _chain(run: nu.Str) -> nu.Nu:
    """Keep the run on its chain: re-resolved after a transfer along it, stopped once it passes a stamp.

    A transfer rewrites ``Run.cell`` (:func:`_rechained`), and the host
    restarts the body under the new chain (:func:`_restarted`). A stamped
    entry along it (a removal here or above) stops the run: interrupt now,
    kill after the stop grace. Woken by the run's own chain only (each
    hop's entry, each node's parents, :func:`~nuspace.utils.watch.follow_chain`),
    never by a removal or a move elsewhere, and followed as ``Run.cell``
    moves. Settles: a chain already right and a stop already asked write
    nothing. Never returns. O(depth) subscriptions, O(depth) reads a wake.
    """
    row = Space.runs[run]
    chain = nu.List(row.cell)
    fresh = _rechained(chain)
    fix = nu.IfDo(row.ended_at.exists().not_().and_(fresh != chain), row.cell.set(fresh))
    asked = row.kill_at.exists()
    stop = nu.IfDo(_passes_stamp(run).and_(asked.not_()), ops.run.stop(run))
    return follow_chain(
        row.cell, atomic(fix) >> atomic(stop), also=row.cell.on_change(), **_RECHECK
    )


# --- the arm ------------------------------------------------------------------------


def _hosted(run: nu.Str, carrier: nu.ObjectRef) -> nu.Nu:
    """A run's life once its carrier is up: started on it, then the race, the carrier let go after."""
    row = Space.runs[run]
    handle = nu.Dict(carrier)
    started = atomic(nu.IfDo(row.ended_at.exists().not_(), ops.run.start(run, carrier=handle)))
    race = nu.Race(_host(run, handle), _due(run, handle), _chain(run))
    going = nu.IfDo(atomic(row.ended_at.exists().not_()), race)
    return nu.TryCatch(started >> going, finally_=POOL.stop(handle))


def _arm(run: nu.Str) -> nu.Nu:
    """One run's whole life in the dispatcher. Runs once per notice of the run.

    It finishes once the run has ended, or a notice of the run ending
    restarts it, and the fresh arm finds it ended. Cancelled while the run
    is live, it lets its carrier go, and the next arm for the run hosts it
    again on a fresh carrier. A raise anywhere in it is reported and ends
    the run ``failed`` with the error text, its live execs with it.
    """
    row = Space.runs[run]

    def failed(why: nu.StrArg) -> nu.Nu:
        return atomic(end_run(run, EXIT_FAILED, why))

    life = nu.let(lambda carrier: _hosted(run, carrier), carrier=POOL.launch())
    going = nu.IfDo(atomic(row.ended_at.exists().not_()), life)
    return _contained(going, failed, "kernel run", run)


def loop() -> nu.Nu:
    """The dispatcher's loop: :func:`_arm` for every run in ``live``. Never returns.

    One arm per run, followed per id: a run added to ``live`` starts its
    arm, a run ending out of it wakes its arm, which reads it ended and
    leaves. Subscribed first, then the runs live already read, so a run
    added meanwhile is not lost. A run's add or end costs the same however
    many runs are live. The arm re-reads the run and acts on what holds:
    a notice is never history.

    No re-read of the live set after startup: a run whose add notification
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
