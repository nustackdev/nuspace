"""``cell_body`` and ``load``: what every run and every exec is wrapped in, wherever it runs.

``cell_body`` is the built-in wrap, on every run, unconditional::

    let(Here: cell, run, env)
      [an exec: its attempt begun, execs.begin]
      Capture                                 its output, told apart per body (nustd.capture)
        TryCatch(
          Race(program, interrupt watch, out flusher)
          the end: ok, or interrupted when an interrupt was asked
        catch: its traceback printed to stderr, then failed with the error
        finally (an exec): cancelled where it stood, ended interrupted)

The program is ``load(cell, env)``: the node's prog fetched from the store
as it is now, constructed where the body runs, through the transforms its
classes select (``nuspace.selector``), then compiled and evaluated. Never
validated: a prog is checked when it is written (``cell.add``,
``set_prog``), not on every run. The dispatcher runs a run's own body on the carrier it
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

Cells prepare their program one at a time per event loop (``_Turn``):
the prog constructed, transformed and compiled, then the next cell's
turn. The handover crosses a loop iteration, so a cell that is ready
does its I/O and sends its first frame while the next one prepares,
instead of every cell of a plane waiting for the last compile.

Interrupt is cooperative: the body watches the store and leaves, so it
reaches a cell however many processes down. Kill is the dispatcher's.
Nothing brackets the program: it brackets its own store access. The
body's own reads and writes are short brackets, never held while it runs.
"""

from __future__ import annotations

import asyncio
import weakref
from contextlib import asynccontextmanager, contextmanager
from typing import TYPE_CHECKING

import nu
from nu.lang import UNSET, Unset
from nuspace import ops
from nuspace.kernel.here import Here
from nuspace.ops.brackets import atomic
from nuspace.selector import selected
from nuspace.shapes import EXIT_FAILED, EXIT_INTERRUPTED, EXIT_OK, OUT_CAP, Space
from nuspace.utils.tree import entry, stamped
from nustd.capture import Capture, OutputRef

from .records import Traceback, end_run, error_text


if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterator

    from nu.lang.runtime import Context


__all__ = ["FLUSH_SECONDS", "cell_body", "load"]


#: How often a body's waiting output is written to its record, in seconds.
FLUSH_SECONDS = 1.0

_RECHECK = {"after": nu.RECHECK_AFTER, "every": nu.RECHECK_EVERY}

#: The output the body's capture caught and has not written yet.
_CAUGHT = OutputRef()


class _Ending(nu.Shape):
    """What a body's last write works out before its commit: the output left, why it failed."""

    out = nu.ObjectRef.slot()
    why = nu.StrRef.slot()


class _Attempt(nu.Shape):
    """An exec body's attempt id, ``""`` when the run was over and nothing began."""

    id = nu.StrRef.slot()


#: Each event loop's turn to prepare a program, made on first use.
_TURNS: weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Lock] = (
    weakref.WeakKeyDictionary()
)


class _Turn(nu.Bracket):
    """Bracket: the body holds its event loop's turn, so one program prepares at a time.

    Construct, transform and compile all hold the loop (construct holds
    the GIL from its thread). A plane starts all its cells at once, so
    without turns every cell's I/O waits behind every sibling's compile
    and all first frames leave together. An ``asyncio.Lock`` hands the
    turn over through a callback on the loop, a loop iteration later, so
    the cell that just compiled gets its I/O polled before the next one
    takes the loop. A sync run has no loop to share: it runs the body.
    """

    def __init__(self, body: nu.Nu) -> None:
        super().__init__(body)

    @contextmanager
    def _open(self, ctx: Context) -> Iterator[Context]:
        yield ctx

    @asynccontextmanager
    async def _aopen(self, ctx: Context) -> AsyncIterator[Context]:
        loop = asyncio.get_running_loop()
        turn = _TURNS.get(loop)
        if turn is None:
            turn = _TURNS[loop] = asyncio.Lock()
        async with turn:
            yield ctx


def _program(cell: nu.Nu, env: nu.Nu) -> nu.Nu:
    """The prog of ``cell`` prepared in its loop's turn, then run on the loop."""
    return nu.ParallelAsync(nu.MProgram(_Turn(load(cell, env).compile())).eval())


def load(cell: nu.ListArg, env: nu.DictArg[str, object] | Unset = UNSET) -> nu.MNu:
    """The prog of the node ``cell`` names, constructed and transformed by its selectors: an ``MNu``.

    Fetches the prog and the node's classes as they are now (in a snapshot
    of their own, closed before the program runs), offers ``plane`` (the
    plane it was reached through, ``""`` for root) and ``cell`` (its node
    id) to its entry point, then applies the transforms the selectors bound
    here give its classes, in order (:mod:`nuspace.selector`: devices'
    first, innermost, then the assembly's). Entries read ``env``; a missing
    namespace means no transform. Used by the dispatcher and by
    ``cell_body`` for every child, in any process holding the selectors:
    nothing runs untransformed. With none bound there, the program runs as
    constructed. ``.compile().eval()`` drives it, with no law check: the
    prog was validated when it was written.

    Args:
        cell: The chain from root, a list of ids or a term yielding one.
        env: The run's env, what selector entries read. Absent: an empty one.
    """
    ids = nu.List(cell)
    node = nu.Str(ids[-1])
    plane = nu.Str(nu.If(ids.len() > 1, ids[-2], ""))
    row = Space.nodes[node]
    term = nu.MNu(atomic(row.prog.construct(scope={"plane": plane, "cell": node})))
    classes = atomic(row.classes.fallback([]))
    held = nu.Dict.create() if env is UNSET else nu.Dict(env)
    return term.transform(selected(classes, ids, held))


def _flush(out: nu.Nu) -> nu.Nu:
    """Append waiting output to ``out``, if there is any. One commit."""
    taken = _CAUGHT.take()
    return nu.IfDo(_CAUGHT.pending(), nu.let(lambda t: atomic(out.extend(t)), t=taken))


def _finish(end: nu.Nu, out: nu.Nu, *, error: nu.Nu | Unset = UNSET) -> nu.Nu:
    """The last write: the output left, then ``end``. One commit, its own guard inside.

    The output and the error text are worked out before the commit, so a
    retry on conflict takes nothing twice.
    """
    commit = atomic(out.extend(_Ending.out) >> end)
    fields: dict[str, object] = {"out": _CAUGHT.take(final=True)}
    if error is not UNSET:
        fields["why"] = error
    return nu.let(_Ending, commit, **fields)


def _failed(err: nu.Nu, end: nu.Nu, out: nu.Nu) -> nu.Nu:
    """The traceback printed to stderr, as Python prints an uncaught one, then the last write."""
    shown = nu.print(Traceback(err), file=nu.STDERR, end="")
    return shown >> _finish(end, out, error=error_text(err))


def _run_body(run: nu.Str, cell: nu.Nu, env: nu.Nu) -> nu.Nu:
    """A run's own body: its prog to its end, the run's end written."""
    row = Space.runs[run]
    asked = row.interrupt_at.exists()
    open_ = row.ended_at.exists().not_()
    # Level: a missed notification would leave it running, so re-check.
    interrupted = nu.WaitUntil(atomic(row.interrupt_at.on_change()), atomic(asked), **_RECHECK)

    def ending(exit: nu.StrArg, why: nu.StrArg = "") -> nu.Nu:
        return nu.IfDo(open_, end_run(run, exit, why))

    program = _program(cell, env)
    exit = nu.If(atomic(asked), EXIT_INTERRUPTED, EXIT_OK)
    done = nu.Race(program, interrupted, nu.ForeverDo(nu.Delay(FLUSH_SECONDS) >> _flush(row.out)))
    finished = done >> _finish(ending(exit), row.out)
    return nu.TryCatch(
        finished, catch=lambda err: _failed(err, ending(EXIT_FAILED, _Ending.why), row.out)
    )


def _broken(chain: nu.Nu) -> nu.Bool:
    """Whether an entry along ``chain`` is stamped or gone: the cell was removed or moved. O(depth)."""
    ids = nu.List(chain)

    def gone(pair: nu.Nu) -> nu.Nu:
        parent, node = nu.Tuple(pair)[0], nu.Tuple(pair)[1]
        return nu.If(entry(parent, node).name.exists(), stamped(parent, node), True)

    return nu.Bool(nu.AnyOf(nu.Map(nu.Zip(ids[:-1], ids[1:]), gone)))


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
        .or_(since)
        .or_(rows.ended_at.exists())
        .or_(_broken(row.cell))
    )


def _asked_change(run: nu.Str, key: nu.Str) -> nu.Nu:
    """What may ask an exec's attempt to leave: its own interrupt and stop, its run's interrupt and end.

    The four slots ``asked`` reads, never the rows: an output flush, the
    run's or the exec's own, wakes no body.
    """
    row = Space.execs[run].cells[key]
    rows = Space.runs[run]
    return nu.OnAny(
        row.interrupt_at.on_change(),
        row.stopped_at.on_change(),
        rows.interrupt_at.on_change(),
        rows.ended_at.on_change(),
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
        .or_(since)
        .or_(rows.ended_at.exists())
    )
    # Level, no re-checks: one per live cell, so a re-check costs per cell, not per run.
    interrupted = nu.WaitUntil(atomic(_asked_change(run, key)), atomic(asked))

    def ending(exit: nu.StrArg, why: nu.StrArg = "") -> nu.Nu:
        return ops.execs.end(run, key, attempt, exit, why)

    program = _program(cell, env)
    exit = nu.If(atomic(asked), EXIT_INTERRUPTED, EXIT_OK)
    flusher = nu.ForeverDo(nu.Delay(FLUSH_SECONDS) >> _flush(row.out))
    finished = nu.Race(program, interrupted, flusher) >> _finish(ending(exit), row.out)
    caught = nu.TryCatch(
        finished,
        catch=lambda err: _failed(err, ending(EXIT_FAILED, _Ending.why), row.out),
        # Cancelled where it stood: by its plane's reconcile (a restart, an
        # edit, a stop, a removal, a move), it ends interrupted. Torn down
        # with its process or its run (a kill, a close, a crash), it is
        # left to whoever ends the run: killed, closed, lost.
        finally_=atomic(nu.IfDo(mine.and_(_unwanted(run, key)), ending(EXIT_INTERRUPTED))),
    )
    begin = atomic(ops.execs.begin(run, key, cell, version=version, ran=ran, into=_Attempt.id))
    held = begin >> nu.IfDo(attempt != "", Capture(OUT_CAP, body=caught))
    return nu.let(_Attempt, held, id="")


def cell_body(
    cell: nu.ListArg,
    *,
    run: nu.StrArg,
    env: nu.DictArg[str, object] | Unset = UNSET,
    key: nu.StrArg | Unset = UNSET,
    version: nu.IntArg = 0,
    ran: nu.StrArg = "",
) -> nu.Nu:
    """A run's or an exec's whole life where it runs, as one term: ``Here`` bound, start, end.

    Args:
        cell: The chain from root to the node it runs: a list or a term.
        run: The kernel run it executes under.
        env: The env it runs with; children inherit it.
        key: Absent for the run's own body (the dispatcher's); the exec's key
            (the chain below the run's cell) for a cell inside the run.
        version: An exec's ``prog_version``, from its reconcile key.
        ran: An exec's restart token, from its reconcile key.

    Returns:
        A term to run in any process holding the stores: every id is a
        value or a term read where it runs.
    """
    held = nu.Dict.create() if env is UNSET else nu.Dict(env)
    r = nu.Str(run)
    if key is UNSET:
        body = Capture(OUT_CAP, body=_run_body(r, Here.cell, Here.env))
    else:
        body = _exec_body(r, Here.cell, Here.env, nu.Str(key), version, ran)
    return nu.let(Here, body, cell=nu.List(cell), run=r, env=held)
