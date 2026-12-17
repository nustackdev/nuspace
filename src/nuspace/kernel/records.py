"""The record writes bodies, the dispatcher, reap and close share: guarded ends, the live sets, error text.

The live indexes' sets (:func:`seed_live`) are the kernel's to make:
``Space.run_indexes.live`` lists the top-level Runs asked for and not
ended, the ops write it and the dispatcher trusts it. The kernel's seed
(:func:`~.driver.seed`) runs :func:`seed_live` in its own commit, after
core's; reap runs it again when it has to clear ``live``.

Reap and close end only what a kernel started (:func:`end_started`): a
top-level Run ``running``. One ``pending`` (never started, or mid
restart) is an ask, not a leftover, and stays for the next kernel.

A Run ends through :func:`end_run`, at every level: its body, the
dispatcher (killed, failed, unended), reap (lost), close (interrupted).
It is guarded (a no-op on no row or an ``ended`` Run, so a race to an end
that is normal harms nothing) and ends every live Run below it with the
same exit first: a killed Run's children died with its processes. Bare
terms, the caller brackets them.
"""

from __future__ import annotations

import traceback

import nu
from nu.lang import UNSET, Unset
from nuspace import ops
from nuspace.shapes import STATE_ENDED, STATE_RUNNING, Space
from nuspace.utils import keys_of


__all__ = [
    "Traceback",
    "end_run",
    "end_started",
    "error_text",
    "live_below",
    "live_children",
    "live_runs",
    "seed_live",
    "started",
]


def seed_live() -> nu.Nu:
    """The run indexes' live sets, made where missing. Bare: the caller brackets it. Safe on every open.

    ``live_by`` missing (a space made before it) is filled from ``live``,
    each Run under its ``by`` (none for a Run with no ``by``): O(live
    Runs), once.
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
    """Every top-level Run asked for and not ended, as a list. A read."""
    return keys_of(Space.run_indexes.live)


def live_children(run: nu.StrArg) -> nu.List:
    """The child Runs of ``run`` whose attempt is live, as a list of Run ids. A read: O(those)."""
    row = Space.runs[run]
    return nu.List(nu.Collect(nu.Map(keys_of(row.live_children), lambda c: row.children[c])))


def live_below(run: nu.StrArg) -> nu.List:
    """Every live Run below ``run``, by ``live_children`` then ``children``, deepest first. A read.

    Level by level from ``run``'s live children down, then reversed, so a
    Run comes before its parent. O(live descendants) reads.
    """

    def level(frontier: nu.Nu) -> nu.List:
        kids = nu.Map(frontier, lambda r: live_children(nu.Str(r)))
        return nu.List(nu.Collect(nu.Flatten(kids)))

    walk = nu.StepUntil(
        nu.List.of(nu.List.of(), live_children(run)),
        lambda at: nu.List.of(nu.List(at)[0] + nu.List(at)[1], level(nu.List(at)[1])),
        lambda at: nu.List(nu.List(at)[1]).len() == 0,
    )
    return nu.List(nu.Collect(nu.Reversed(nu.List(walk)[0])))


def _open(run: nu.StrArg) -> nu.Bool:
    """Whether the Run has a row and it has not ended."""
    rows = Space.runs
    return nu.Bool(nu.If(rows.contains(run), rows[run].state.fallback("") != STATE_ENDED, False))


def _settled(run: nu.StrArg, exit: nu.StrArg, error: nu.StrArg) -> nu.Nu:
    """One Run's live attempt ended with ``exit``, whatever attempt it is on. Bare."""
    row = Space.runs[run]
    return ops.run.settle(
        run, version=row.version.fallback(0), ran=row.ran.fallback(""), exit=exit, error=error
    )


def end_run(
    run: nu.StrArg,
    exit: nu.StrArg,
    error: nu.StrArg = "",
    *,
    attempt: nu.StrArg | Unset = UNSET,
) -> nu.Nu:
    """The Run ended with ``exit``, every live Run below it first. A no-op on no row or an ``ended`` Run.

    The live descendants are settled deepest first (:func:`live_below`),
    each with the same ``exit``. Then the Run itself: its live attempt
    ended (``nuspace.run.end``); with none (``pending``: never begun, or
    mid restart), one recorded ended (``nuspace.run.settle`` under its
    token), so it does not stay pending with nobody to begin it.

    ``attempt`` given (what a body passes): only while that attempt is the
    Run's live one, so a body never ends an attempt that replaced its own.
    Cost: O(live descendants).
    """
    row = Space.runs[run]
    below = nu.ForEachDo(live_below(run), lambda r: _settled(nu.Str(r), exit, error))
    running = row.state.fallback("") == STATE_RUNNING
    current = nu.Str(row.attempt.fallback(""))
    own = nu.IfDo(
        running,
        ops.run.end(run, current, exit, error),
        ops.run.settle(
            run, version=row.version.fallback(0), ran=row.token.fallback(""), exit=exit, error=error
        ),
    )
    ended = below >> own
    if attempt is UNSET:
        return nu.IfDo(_open(run), ended)
    mine = running.and_(current == attempt)
    return nu.IfDo(_open(run), nu.IfDo(mine, ended))


def started(run: nu.StrArg) -> nu.Bool:
    """Whether a kernel started the top-level Run: it is ``running``. A read: one point read."""
    return nu.Bool(Space.runs[run].state.fallback("") == STATE_RUNNING)


def end_started(exit: nu.StrArg, error: nu.StrArg) -> nu.Nu:
    """Every live top-level Run a kernel started ended ``exit`` with ``error``, every live Run below it too. Bare.

    A ``pending`` Run (never started, or mid restart) is left for the next
    kernel. Each through its guarded end, so one ended meanwhile is
    skipped. Walks the live indexes only, never history: O(what is live).
    """
    return nu.ForEachDo(
        live_runs(),
        lambda r: nu.IfDo(started(nu.Str(r)), end_run(nu.Str(r), exit, error)),
    )
