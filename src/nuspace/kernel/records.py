"""The record writes the dispatcher, reap and close share: guarded ends, and the live sets read.

Reap and close end only what a kernel started (:func:`end_started`): a run
asked for and never started is an ask, not a leftover, and stays live and
pending for the next kernel to start.

``nuspace.run.end`` raises on a run that ended already: ending twice is a
driver bug. A driver often races another writer to an end that is normal
(a kill and a body finishing at once, a cancelled arm as the space
closes), so it ends through these: the op when the row is there and not
ended yet, nothing otherwise. Ending a run here ends its live execs with
it, with the same exit: a killed run's cells died with its processes.
Bare terms, the caller brackets them.
"""

from __future__ import annotations

import nu
from nuspace import ops
from nuspace.shapes import Space
from nuspace.utils import keys_of


__all__ = ["end_run", "end_started", "live_execs", "live_runs", "started"]


def live_runs() -> nu.Nu:
    """Every run asked for and not ended, as a list. A read."""
    return keys_of(Space.run_indexes.live)


def live_execs(run: nu.StrArg) -> nu.Nu:
    """A run's live execs' keys, as a list. A read."""
    return keys_of(Space.execs[run].live)


def _open(run: nu.StrArg) -> nu.Bool:
    """Whether the run has a row and it has not ended."""
    rows = Space.runs
    return nu.Bool(nu.If(rows.contains(run), rows[run].ended_at.exists().not_(), False))


def _end_exec(run: nu.StrArg, key: nu.StrArg, exit: nu.StrArg, error: nu.StrArg) -> nu.Nu:
    """One live exec ended with the run's exit, whatever attempt it is on. Bare."""
    row = Space.execs[run].cells[key]
    return ops.execs.settle(
        run,
        key,
        row.cell,
        version=row.version.fallback(0),
        ran=row.ran.fallback(""),
        exit=exit,
        error=error,
    )


def end_run(run: nu.StrArg, exit: nu.StrArg, error: nu.StrArg = "") -> nu.Nu:
    """``nuspace.run.end`` and its live execs ended with it, unless the run ended already or has no row.

    The execs first, read off the run's live set: O(its live execs).
    """
    execs = nu.ForEachDo(live_execs(run), lambda k: _end_exec(run, nu.Str(k), exit, error))
    return nu.IfDo(_open(run), execs >> ops.run.end(run, exit, error))


def started(run: nu.StrArg) -> nu.Bool:
    """Whether a kernel started the run (``started_at`` set). A read: one point read."""
    return nu.Bool(Space.runs[run].started_at.exists())


def end_started(exit: nu.StrArg, error: nu.StrArg) -> nu.Nu:
    """Every live run a kernel started ended ``exit`` with ``error``, its live execs with it. Bare.

    A run asked for and never started is left live and pending. Each run
    through its guarded end, so one ended meanwhile is skipped. An ``ok``
    or ``interrupted`` exit is written ``failed`` when an exec's latest
    attempt failed, as ``run.end`` has it. Walks the live indexes only,
    never history: O(what is live).
    """
    return nu.ForEachDo(
        live_runs(),
        lambda r: nu.IfDo(started(nu.Str(r)), end_run(nu.Str(r), exit, error)),
    )
