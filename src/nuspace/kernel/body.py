"""``cell_body`` and ``load``: what every attempt of every Run is wrapped in, wherever it runs.

``cell_body`` is the built-in wrap, one at every level, unconditional::

    its attempt begun (run.begin): nothing runs when it may not begin
    let(Here: run, attempt, cell, env)
      Capture                                 its output, told apart per body (nustd.capture)
        TryCatch(
          Race(program, the one watch, out flusher)
          the end: ok, or interrupted when it was asked to leave
        catch: its traceback printed to stderr, then failed with the error
        finally: cancelled where it stood and no longer wanted, ended interrupted)

The program is ``load(cell, env)``: the node's prog fetched from the store
as it is now, constructed where the body runs, through the transforms its
classes select (``nuspace.selector``), then compiled and evaluated. Never
validated: a prog is checked when it is written (``cell.add``,
``set_prog``), not on every run. The dispatcher runs a top-level Run's
body on the carrier it hosts the Run on; a plane's prog runs a child's
wherever it places it (nuverse's core progs: ``supervise``). Its ids ride
in as values, so the body works in any process holding the stores.

**The one watch**, at every level: the program races its own
``interrupt_at`` and ``stopped_at``, its ``parent_run``'s ``interrupt_at``
asked since the attempt began, and its ``parent_run`` leaving
``running``. Restarts need no watch: the manager cancels the body (the
dispatcher at top level, the parent's reconcile for a child). Its end goes
through :func:`~.records.end_run`, so whatever is still live below it ends
with it. Cancelled where it stood and no longer wanted (stopped, the
token moved, the prog version moved, interrupted, the parent not running,
its own entry stamped or gone), it ends ``interrupted``: the Run goes
``pending`` when a restart moved the token, else ``ended``. Torn down with
its process (a kill, a close, a crash), it is left to whoever ends the Run.

Cells prepare their program one at a time per event loop (``_Turn``):
the prog constructed, transformed and compiled, then the next cell's
turn. The handover crosses a loop iteration, so a cell that is ready
does its I/O and sends its first frame while the next one prepares,
instead of every cell of a plane waiting for the last compile.

Interrupt is cooperative: the body watches the store and leaves, so it
reaches a cell however many processes down. Kill is the kernel's.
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
from nuspace.shapes import (
    EXIT_FAILED,
    EXIT_INTERRUPTED,
    EXIT_OK,
    OUT_CAP,
    STATE_RUNNING,
    Space,
)
from nuspace.utils.tree import entry, stamped
from nustd.capture import Capture, OutputRef

from .records import Traceback, end_run, error_text


if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterator

    from nu.lang.runtime import Context


__all__ = ["FLUSH_SECONDS", "cell_body", "load"]


#: How often a body's waiting output is written to its record, in seconds.
FLUSH_SECONDS = 1.0

#: The output the body's capture caught and has not written yet.
_CAUGHT = OutputRef()


class _Ending(nu.Shape):
    """What a body's last write works out before its commit: the output left, why it failed."""

    out = nu.ObjectRef.slot()
    why = nu.StrRef.slot()


class _Attempt(nu.Shape):
    """A body's attempt id (``""`` when none began) and the Run its one watch reads as parent.

    ``up`` is the ``parent_run``, or the Run itself at top level: there
    its interrupt is its own and its leaving ``running`` is its end.
    """

    id = nu.StrRef.slot()
    up = nu.StrRef.slot()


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


def _since(row: nu.Nu, up: nu.Nu) -> nu.Bool:
    """Whether the parent was interrupted since the attempt began. Two point reads."""
    return up.interrupt_at.exists().and_(up.interrupt_at >= row.started_at.fallback(0.0))


def _asked(row: nu.Nu, up: nu.Nu) -> nu.Bool:
    """Whether the attempt is asked to leave: its own interrupt or stop, its parent's interrupt or end."""
    return (
        row.interrupt_at.exists()
        .or_(row.stopped_at.exists())
        .or_(_since(row, up))
        .or_(up.state.fallback("") != STATE_RUNNING)
    )


def _gone(row: nu.Nu) -> nu.Bool:
    """Whether the Run's own entry ``(parent, node)`` is stamped or gone: removed or moved. Two point reads.

    Only its own: anything above it moving restarts or stops an ancestor,
    which cancels it.
    """
    parent, node = nu.Str(row.parent), nu.Str(row.node)
    return nu.Bool(nu.If(entry(parent, node).name.exists(), stamped(parent, node), True))


def _unwanted(row: nu.Nu, up: nu.Nu, ran: nu.Nu) -> nu.Bool:
    """Whether a cancelled attempt is no longer wanted where it ran: what a manager's cancel means.

    Stopped, restarted (the token moved past ``ran``), edited (the prog
    version moved), interrupted (its own ask, or its parent's since it
    began), its parent no longer running, or its own entry stamped or gone.
    A read: a few point reads.
    """
    edited = Space.nodes[nu.Str(row.node)].prog_version.fallback(0) != row.version.fallback(0)
    return _asked(row, up).or_(row.token.fallback("") != ran).or_(edited).or_(_gone(row))


def _asked_change(row: nu.Nu, up: nu.Nu) -> nu.Nu:
    """What may ask an attempt to leave: its own interrupt and stop, its parent's interrupt and state.

    The four slots :func:`_asked` reads, never the rows: an output flush
    wakes no body.
    """
    return nu.OnAny(
        row.interrupt_at.on_change(),
        row.stopped_at.on_change(),
        up.interrupt_at.on_change(),
        up.state.on_change(),
    )


def _attempt(run: nu.Str, cell: nu.Nu, env: nu.Nu, ran: nu.Nu) -> nu.Nu:
    """The attempt's life once begun: the prog to its end, the end written."""
    row = Space.runs[run]
    up = Space.runs[nu.Str(_Attempt.up)]
    attempt = nu.Str(_Attempt.id)
    mine = (row.attempt.fallback("") == attempt).and_(row.state.fallback("") == STATE_RUNNING)
    # Level, no re-checks: one per live attempt, so a re-check costs per cell.
    interrupted = nu.WaitUntil(atomic(_asked_change(row, up)), atomic(_asked(row, up)))

    def ending(exit: nu.StrArg, why: nu.StrArg = "") -> nu.Nu:
        return end_run(run, exit, why, attempt=attempt)

    program = _program(cell, env)
    exit = nu.If(atomic(_asked(row, up)), EXIT_INTERRUPTED, EXIT_OK)
    flusher = nu.ForeverDo(nu.Delay(FLUSH_SECONDS) >> _flush(row.out))
    finished = nu.Race(program, interrupted, flusher) >> _finish(ending(exit), row.out)
    unwanted = mine.and_(_unwanted(row, up, ran))
    return nu.TryCatch(
        finished,
        catch=lambda err: _failed(err, ending(EXIT_FAILED, _Ending.why), row.out),
        # Cancelled where it stood: by its manager (a restart, an edit, a
        # stop, a removal, a move), it ends interrupted. Torn down with its
        # process (a kill, a close, a crash), it is left to whoever ends
        # the Run: killed, closed, lost.
        finally_=atomic(nu.IfDo(unwanted, ending(EXIT_INTERRUPTED))),
    )


def cell_body(
    cell: nu.ListArg,
    *,
    run: nu.StrArg,
    env: nu.DictArg[str, object] | Unset = UNSET,
    version: nu.IntArg = 0,
    ran: nu.StrArg = "",
) -> nu.Nu:
    """One attempt of a Run where it runs, as one term: begun, ``Here`` bound, its end written.

    The same at every level. Nothing runs when the attempt may not begin
    (``nuspace.run.begin``: the Run ended at top level, stopped, or its
    parent not running).

    Args:
        cell: The chain from root to the node it runs: a list or a term.
            Relative paths and ``..`` only, never identity.
        run: The Run this body is an attempt of (a child's own Run, not its parent's).
        env: The env it runs with, what its manager hands it: at top level
            ``Run.env``, for a child its parent's ``Here.env``, maybe merged.
        version: The node's ``prog_version`` it loads, from its manager's key.
        ran: The restart token it begins under, from its manager's key.

    Returns:
        A term to run in any process holding the stores: every id is a
        value or a term read where it runs.
    """
    held = nu.Dict.create() if env is UNSET else nu.Dict(env)
    r = nu.Str(run)
    chain = nu.List(cell)
    row = Space.runs[r]
    upward = nu.Str(row.parent_run.fallback(""))
    body = Capture(OUT_CAP, body=_attempt(r, Here.cell, Here.env, ran))
    bound = nu.let(Here, body, run=r, attempt=_Attempt.id, cell=chain, env=held)
    begin = atomic(ops.run.begin(r, version=version, ran=ran, into=_Attempt.id))
    began = begin >> nu.IfDo(nu.Str(_Attempt.id) != "", bound)
    return nu.let(_Attempt, began, id="", up=atomic(nu.If(upward == "", r, upward)))
