"""The dispatcher: one arm per live run, each hosted on a carrier of the kernel's pool.

The ops write what is wanted (``run.add``, ``interrupt_at``, ``kill_at``);
the dispatcher hosts top-level runs and makes the rest true. It knows
nothing of depth, backends or run modes: a run is one ``cell_body`` of the
node it names, the node's prog decides what runs inside it and where. It
folds over ``run_indexes.live``. An arm, for run ``r``::

    a carrier launched from the kernel's mp pool (a warm spare when there is one)
    one commit: run.start(r, carrier), unless r ended (revoked) meanwhile
    race
      host      cell_body(r's chain) teleported to the carrier, to its end;
                the body writes the run's end. A carrier lost under it ends
                the run failed; a body back without an end, failed too
      due       once kill_at has passed: the run and its live execs ended
                killed, then the carrier killed (its process group, and
                every carrier below it with it)
      removals  a removal anywhere: r stopped once when its chain passes a
                stamped entry (interrupt now, kill after the stop grace)
    finally: the carrier let go (stop, shielded)

Whoever kills a run writes its end. Interrupt is cooperative and needs no
arm: every body watches the store.

Every fold here is level and opts in to the standard re-checks
(``nu.RECHECK_AFTER``, ``nu.RECHECK_EVERY``): a missed notification would
leave a run unhosted, unkilled or unstopped. An arm catches its own raise:
it is reported on stdout and ends that run ``failed`` with the error text
(unless it ended already), its carrier still let go, and nothing else dies.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.time
from nuspace import ops
from nuspace.ops.brackets import atomic
from nuspace.shapes import EXIT_FAILED, EXIT_KILLED, Space
from nuspace.utils import keys_of
from nuspace.utils.policies import report
from nuspace.utils.tree import stamped
from nustd.functools import reduce
from nustd.pool.pools import mp

from .body import cell_body
from .envs import KernelConfig
from .interactions import ErrorText, LostText
from .records import end_run


if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

    from .envs import EnvFactory


__all__ = ["ORPHAN", "POOL", "UNENDED", "bound", "loop"]


#: The kernel's pool: the assembly's mp pool, its carriers holding the stores.
POOL = mp.Pool()

_live = Space.run_indexes.live

#: The standard re-check schedule every fold here opts in to.
_RECHECK = {"after": nu.RECHECK_AFTER, "every": nu.RECHECK_EVERY}

#: A run whose body came back without writing its end.
UNENDED = "Run's body returned without writing its end"

#: A run started by an arm that is gone, so nothing hosts it.
ORPHAN = "Run lost its dispatcher arm"


# --- containment -----------------------------------------------------------------


def _contained(arm: nu.Nu, fail: Callable[[nu.StrArg], nu.Nu], name: str, id: nu.StrArg) -> nu.Nu:
    """``arm``, a raise out of it reported, then ``fail`` given the error text to write the end."""
    return nu.TryCatch(
        arm,
        catch=lambda err: (
            report(name, id, ErrorText(err))
            >> nu.TryCatch(
                nu.let(lambda why: fail(why), why=ErrorText(err)),
                catch=lambda again: report(name, id, ErrorText(again)),
            )
        ),
    )


# --- the race ------------------------------------------------------------------------


def _run_body(run: nu.ObjectRef, cell: nu.ObjectRef, env: nu.ObjectRef) -> nu.Nu:
    """The run's own ``cell_body``, over the values the teleport ships."""
    return cell_body(cell, run=nu.Str(run), env=env)


def _host(run: nu.Str, carrier: nu.Nu) -> nu.Nu:
    """The run's body on its carrier, to its end. A carrier lost, or no end written, ends it failed."""
    row = Space.runs[run]

    def lost(err: nu.Nu) -> nu.Nu:
        return atomic(end_run(run, EXIT_FAILED, LostText(err)))

    teleported = POOL.teleport(
        _run_body, carrier, run=run, cell=atomic(row.cell), env=atomic(row.env.fallback({}))
    )
    unended = nu.IfDo(atomic(row.ended_at.exists().not_()), atomic(end_run(run, EXIT_FAILED, UNENDED)))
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
    hit = reduce(
        lambda found, pair: nu.Bool(found).or_(stamped(nu.Tuple(pair)[0], nu.Tuple(pair)[1])),
        nu.Zip(ids[:-1], ids[1:]),
        False,
    )
    return nu.Bool(hit)


def _removals(run: nu.Str) -> nu.Nu:
    """Stop the run once its chain passes a stamped entry: interrupt now, kill after the stop grace.

    Woken by the removal log, one subscription; settles: once asked, a
    later pass writes nothing. Never returns.
    """
    row = Space.runs[run]
    asked = row.kill_at.exists()
    stop = nu.IfDo(_passes_stamp(run).and_(asked.not_()), ops.run.stop(run))
    return nu.Reconcile(atomic(Space.removed.on_change()), atomic(stop), **_RECHECK)


# --- the arm ------------------------------------------------------------------------


def _hosted(run: nu.Str, carrier: nu.ObjectRef) -> nu.Nu:
    """A run's life once its carrier is up: started, then the race, the carrier let go after."""
    row = Space.runs[run]
    handle = nu.Dict(carrier)
    started = atomic(
        nu.IfDo(row.ended_at.exists().not_(), ops.run.start(run, carrier=handle))
    )
    race = nu.Race(_host(run, handle), _due(run, handle), _removals(run))
    going = nu.IfDo(atomic(row.ended_at.exists().not_()), race)
    return nu.TryCatch(started >> going, finally_=POOL.stop(handle))


def _arm(run: nu.Str) -> nu.Nu:
    """One run's whole life in the dispatcher. Runs once per appearance in ``live``.

    It finishes once the run has ended, or the fold cancels it as the run
    leaves the live set. A raise anywhere in it is reported and ends the
    run ``failed`` with the error text, its live execs with it.
    """
    row = Space.runs[run]

    def failed(why: nu.StrArg) -> nu.Nu:
        return atomic(end_run(run, EXIT_FAILED, why))

    life = nu.let(lambda carrier: _hosted(run, carrier), carrier=POOL.launch())
    once = nu.IfDo(atomic(row.started_at.exists()), failed(ORPHAN), life)
    pending = atomic(row.ended_at.exists().not_())
    return _contained(nu.IfDo(pending, once), failed, "kernel run", run)


def loop() -> nu.Nu:
    """The dispatcher's loop: :func:`_arm` for every run in ``live``. Never returns.

    Needs :func:`bound` around it, inside the stores and the kernel's mp
    pool, and reap run before it (``nuspace.kernel.reap``): it trusts the
    live indexes. The last step of :func:`~nuspace.kernel.driver`.
    """
    return nu.ReconcileLatestEach(
        atomic(keys_of(_live)),
        atomic(_live.on_change()),
        lambda r: _arm(nu.Str(r)),
        **_RECHECK,
    )


def bound(
    *,
    envs: Mapping[str, EnvFactory] | None = None,
    space_envs: Sequence[Sequence[str] | str] = (),
) -> nu.Provide:
    """What the kernel needs bound around it: its config. Goes inside the stores and the pool.

    Args:
        envs: Env factories by name (:mod:`~nuspace.kernel.envs`). Kept for
            the rules that replace them; nothing applies them now.
        space_envs: Env specs every run executes inside, outermost.
    """
    return nu.Provide(KernelConfig, kwargs={"envs": envs, "space_envs": space_envs})
