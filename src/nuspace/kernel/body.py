"""``cell_body`` and ``load``: what every run and every exec is wrapped in, wherever it runs.

``cell_body`` is the built-in wrap, on every run, unconditional::

    let(Here: cell, run, env)
      [an exec: its attempt begun, execs.begin]
      With(Captured)                          its output, told apart per body
        TryCatch(
          Race(program, interrupt watch, out flusher)
          the end: ok, or interrupted when an interrupt was asked
        catch: failed, with the error and its traceback in the output
        finally (an exec): cancelled where it stood, ended interrupted)

The program is ``load(cell, env)``: the node's prog fetched from the store
as it is now, the rules matching its classes applied, constructed where
the body runs. The dispatcher runs a run's own body on the carrier it
hosts the run on; a plane's prog runs a child's wherever it places it
(nuverse's core progs: ``supervise``). Its ids ride in as values,
so the body works in any process holding the stores.

Two kinds of body, one wrap:

- **a run's own** (``key`` None): the dispatcher wrote ``run.start``; the
  body writes the run's end (and ends whatever exec is still live in it),
  watches ``Run.interrupt_at``, flushes into ``Run.out``.
- **an exec** (``key`` given): the body begins an attempt (``execs.begin``,
  nothing runs when the run is over), writes its end, watches its own
  ``interrupt_at`` and ``stopped_at``, the run's ``interrupt_at`` asked
  since it started, and the run's end; flushes into ``Exec.out``.

Interrupt is cooperative: the body watches the store and leaves, so it
reaches a cell however many processes down. Kill is the dispatcher's.
Nothing brackets the program: it brackets its own store access. The
body's own reads and writes are short brackets, never held while it runs.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nu.prog
from nuspace import ops
from nuspace.ops.brackets import atomic
from nuspace.places import Here
from nuspace.shapes import EXIT_FAILED, EXIT_INTERRUPTED, EXIT_OK, Space
from nuspace.utils.tree import entry, stamped
from nustd.functools import reduce

from .interactions import Captured, ErrorText, HasOut, Ruled, RulesRef, TakeOut
from .records import end_run


if TYPE_CHECKING:
    from collections.abc import Mapping


__all__ = ["FLUSH_SECONDS", "cell_body", "load"]


#: How often a body's waiting output is written to its record, in seconds.
FLUSH_SECONDS = 1.0

_RECHECK = {"after": nu.RECHECK_AFTER, "every": nu.RECHECK_EVERY}


class _Ending(nu.Shape):
    """What a body's last write works out before its commit: the output left, why it failed."""

    out = nu.ObjectRef.slot()
    why = nu.StrRef.slot()


class _Attempt(nu.Shape):
    """An exec body's attempt id, ``""`` when the run was over and nothing began."""

    id = nu.StrRef.slot()


def load(cell: nu.ListArg, env: Mapping[str, object] | nu.Nu | None = None) -> nu.Nu:
    """The prog of the node ``cell`` names, as a term yielding the program to run, rules applied.

    Fetches the prog and the node's classes as they are now (in a snapshot
    of their own, closed before the program runs), offers ``plane`` (the
    plane it was reached through, ``""`` for root) and ``cell`` (its node
    id) to its entry point, then puts the program through the rules
    matching the node's classes, in order (:mod:`.rules`: devices' first,
    innermost, then the assembly's). Rules read ``env``; a missing
    namespace means no wrap. Used by the dispatcher and by ``cell_body``
    for every child, in any process holding the rules: nothing runs
    unrewritten. With no rules bound there, the program runs as loaded.

    Args:
        cell: The chain from root, a list of ids or a term yielding one.
        env: The run's env, what rules read. None is an empty one.
    """
    held = env if isinstance(env, nu.Nu) else nu.Literal(dict(env or {}))
    ids = nu.List(cell)
    node = nu.Str(ids[-1])
    plane = nu.Str(nu.If(nu.Int(nu.Len(ids)) > 1, ids[-2], ""))
    row = Space.nodes[node]
    program = atomic(row.prog.load(scope={"plane": plane, "cell": node}))
    classes = atomic(row.classes.fallback([]))
    return Ruled(RulesRef(), program, classes, ids, held)


def _flush(out: nu.Nu) -> nu.Nu:
    """Append waiting output to ``out``, if there is any. One commit."""
    return nu.IfDo(HasOut(), nu.let(lambda taken: atomic(out.extend(taken)), taken=TakeOut()))


def _finish(
    end: nu.Nu, out: nu.Nu, *, error: nu.Nu | None = None, extra: nu.Nu | str = ""
) -> nu.Nu:
    """The last write: the output left, then ``end``. One commit, its own guard inside.

    The output and the error text are worked out before the commit, so a
    retry on conflict takes nothing twice.
    """
    commit = atomic(out.extend(_Ending.out) >> end)
    fields: dict[str, object] = {"out": TakeOut(extra, final=True)}
    if error is not None:
        fields["why"] = error
    return nu.let(_Ending, commit, **fields)


def _run_body(run: nu.Str, cell: nu.Nu, env: nu.Nu) -> nu.Nu:
    """A run's own body: its prog to its end, the run's end written."""
    row = Space.runs[run]
    asked = row.interrupt_at.exists()
    open_ = row.ended_at.exists().not_()
    # Level: a missed notification would leave it running, so re-check.
    interrupted = nu.WaitUntil(atomic(row.interrupt_at.on_change()), atomic(asked), **_RECHECK)

    def ending(exit: nu.StrArg, why: nu.StrArg = "") -> nu.Nu:
        return nu.IfDo(open_, end_run(run, exit, why))

    program = nu.ParallelAsync(nu.prog.Eval(load(cell, env)))
    exit = nu.If(atomic(asked), EXIT_INTERRUPTED, EXIT_OK)
    done = nu.Race(program, interrupted, nu.ForeverDo(nu.Delay(FLUSH_SECONDS) >> _flush(row.out)))
    finished = done >> _finish(ending(exit), row.out)
    return nu.TryCatch(
        finished,
        catch=lambda err: _finish(
            ending(EXIT_FAILED, _Ending.why),
            row.out,
            error=ErrorText(err),
            extra=ErrorText(err, full=True),
        ),
    )


def _broken(chain: nu.Nu) -> nu.Bool:
    """Whether an entry along ``chain`` is stamped or gone: the cell was removed or moved. O(depth)."""
    ids = nu.List(chain)
    hit = reduce(
        lambda found, pair: nu.Bool(found).or_(
            nu.Bool(
                nu.If(
                    entry(nu.Tuple(pair)[0], nu.Tuple(pair)[1]).name.exists(),
                    stamped(nu.Tuple(pair)[0], nu.Tuple(pair)[1]),
                    True,
                )
            )
        ),
        nu.Zip(ids[:-1], ids[1:]),
        False,
    )
    return nu.Bool(hit)


def _unwanted(run: nu.Str, key: nu.Str) -> nu.Bool:
    """Whether the exec's attempt is no longer wanted where it runs: what a reconcile death means.

    Stopped, restarted (token moved), edited (prog version moved),
    interrupted (its own ask, or its run's since it started), its run
    over, or its chain broken (removed, moved). A read: O(depth).
    """
    row = Space.execs[run].cells[key]
    rows = Space.runs[run]
    node = nu.Str(row.node.fallback(""))
    since = rows.interrupt_at.exists().and_(rows.interrupt_at >= row.started_at.fallback(0.0))
    edited = Space.nodes[node].prog_version.fallback(0) != row.version.fallback(0)
    return (
        row.stopped_at.exists()
        .or_(row.token.fallback("") != row.ran.fallback(""))
        .or_(edited)
        .or_(row.interrupt_at.exists())
        .or_(nu.Bool(since))
        .or_(rows.ended_at.exists())
        .or_(_broken(row.cell))
    )


def _exec_body(
    run: nu.Str, cell: nu.Nu, env: nu.Nu, key: nu.Str, version: nu.Nu, ran: nu.Nu
) -> nu.Nu:
    """An exec's body: an attempt begun, the prog to its end, the attempt's end written."""
    rows = Space.runs[run]
    row = Space.execs[run].cells[key]
    attempt = nu.Str(_Attempt.id)
    mine = (row.attempt.fallback("") == attempt).and_(ops.execs.live(run, key))
    since = rows.interrupt_at.exists().and_(rows.interrupt_at >= row.started_at.fallback(0.0))
    asked = (
        row.interrupt_at.exists()
        .or_(row.stopped_at.exists())
        .or_(nu.Bool(since))
        .or_(rows.ended_at.exists())
    )
    change = nu.OnAny(atomic(row.on_change()), atomic(rows.on_change()))
    interrupted = nu.WaitUntil(change, atomic(asked), **_RECHECK)

    def ending(exit: nu.StrArg, why: nu.StrArg = "") -> nu.Nu:
        return ops.execs.end(run, key, attempt, exit, why)

    program = nu.ParallelAsync(nu.prog.Eval(load(cell, env)))
    exit = nu.If(atomic(asked), EXIT_INTERRUPTED, EXIT_OK)
    flusher = nu.ForeverDo(nu.Delay(FLUSH_SECONDS) >> _flush(row.out))
    finished = nu.Race(program, interrupted, flusher) >> _finish(ending(exit), row.out)
    caught = nu.TryCatch(
        finished,
        catch=lambda err: _finish(
            ending(EXIT_FAILED, _Ending.why),
            row.out,
            error=ErrorText(err),
            extra=ErrorText(err, full=True),
        ),
        # Cancelled where it stood: by its plane's reconcile (a restart, an
        # edit, a stop, a removal, a move), it ends interrupted. Torn down
        # with its process or its run (a kill, a close, a crash), it is
        # left to whoever ends the run: killed, closed, lost.
        finally_=atomic(nu.IfDo(mine.and_(_unwanted(run, key)), ending(EXIT_INTERRUPTED))),
    )
    begin = atomic(ops.execs.begin(run, key, cell, version=version, ran=ran, into=_Attempt.id))
    held = begin >> nu.IfDo(attempt != "", nu.With(Captured(), body=caught))
    return nu.let(_Attempt, held, id="")


def cell_body(
    cell: nu.ListArg,
    *,
    run: nu.StrArg,
    env: Mapping[str, object] | nu.Nu | None = None,
    key: nu.StrArg | None = None,
    version: nu.IntArg = 0,
    ran: nu.StrArg = "",
) -> nu.Nu:
    """A run's or an exec's whole life where it runs, as one term: ``Here`` bound, start, end.

    Args:
        cell: The chain from root to the node it runs: a list or a term.
        run: The kernel run it executes under.
        env: The env it runs with; children inherit it.
        key: None for the run's own body (the dispatcher's); the exec's key
            (the chain below the run's cell) for a cell inside the run.
        version: An exec's ``prog_version``, from its reconcile key.
        ran: An exec's restart token, from its reconcile key.

    Returns:
        A term to run in any process holding the stores: every id is a
        value or a term read where it runs.
    """
    chain = nu.List(cell)
    held = env if isinstance(env, nu.Nu) else nu.Literal(dict(env or {}))
    r = nu.Str(run)
    if key is None:
        body = nu.With(Captured(), body=_run_body(r, Here.cell, Here.env))
    else:
        body = _exec_body(r, Here.cell, Here.env, nu.Str(key), version, ran)
    return nu.let(Here, body, cell=chain, run=r, env=held)
