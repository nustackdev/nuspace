"""The record writes the dispatcher, reap and close share: guarded ends, the live sets, error text.

The live indexes' sets (:func:`seed_live`) are the kernel's to make:
``Space.run_indexes.live`` lists the runs asked for and not ended, the
ops write it and the dispatcher trusts it. The kernel's seed
(:func:`~.driver.seed`) runs :func:`seed_live` in its own commit, after
core's; reap runs it again when it has to clear ``live``.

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

import traceback

import nu
from nuspace import ops
from nuspace.shapes import Space
from nuspace.utils import keys_of


__all__ = [
    "Traceback",
    "end_run",
    "end_started",
    "error_text",
    "live_execs",
    "live_runs",
    "seed_live",
    "started",
]


def seed_live() -> nu.Nu:
    """The run indexes' live sets, made where missing. Bare: the caller brackets it. Safe on every open.

    ``live_by`` missing (a space made before it) is filled from ``live``,
    each run under its ``by`` (none for a run with no ``by``): O(live
    runs), once.
    """
    idx = Space.run_indexes

    def by(r: nu.ObjectRef) -> nu.Nu:
        run = nu.Str(r)
        asker = nu.Str(Space.runs[run].by.fallback(""))
        return nu.IfDo(asker != "", idx.live_by[asker].ids.set_item(run, True))

    filled = idx.live_by.set(nu.Dict.create()) >> nu.ForEachDo(keys_of(idx.live), by)
    return (
        idx.live.init(nu.Dict.create())
        >> idx.live_by_node.init(nu.Dict.create())
        >> nu.IfDo(idx.live_by.exists().not_(), filled)
    )


def error_text(error: nu.Nu) -> nu.Str:
    """A caught error as one line: ``Type: message``, or ``Type`` alone. What ``TryCatch`` bound."""
    exc = nu.Object(nu.GetAttr(error, "exception", None))
    name = nu.Str(nu.GetAttr(nu.Type(exc), "__name__"))
    text = nu.Str(nu.ToStr(exc))
    return nu.Str(nu.If(exc.is_(None), error, nu.If(text, name + ": " + text, name)))


@nu.host
def Traceback(error: object) -> str:  # noqa: N802
    """``Traceback(err)``: a caught error's whole traceback. Host: nu has no traceback formatting."""
    exc = getattr(error, "exception", None)
    if exc is None:
        return str(error)
    return "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))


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
    return Space.runs[run].started_at.exists()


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
