"""``nuspace.execs``: the ops over ``Space.execs[run]``, the cells executing inside a run.

An exec is one cell's execution inside a kernel-dispatched run, keyed by
the chain below the run's cell (:func:`~nuspace.shapes.run.exec_key`): a
plane's direct child is its own id, a grandchild ``<plane>/<cell>``. The
kernel never dispatches or tracks one. ``cell_body`` writes it
(:func:`begin`, :func:`end`), a plane's prog settles one its placement
lost (:func:`settle`), and the user or an op controls one. A prog finds a
child's key with :func:`key_below`.

- :func:`restart` bumps its restart token: the prog's live reconcile is
  keyed by it, so just that cell runs again.
- :func:`stop` marks it stopped: its ``cell_body`` ends it cooperatively
  and it leaves the live set, until a :func:`restart` clears the mark.
- :func:`interrupt` asks its current attempt to leave, cooperatively.

Two panes on one plane are two runs, so each acts on its own run's execs.
Every op is a bare term the caller brackets (see :mod:`nuspace.ops`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.time
from nuspace.shapes.run import EXIT_FAILED, KEY_SEP, exec_key
from nuspace.shapes.space import Space
from nuspace.utils import MintId
from nuspace.utils.checks import exit_known, row_known


if TYPE_CHECKING:
    from collections.abc import Sequence


__all__ = [
    "begin",
    "end",
    "interrupt",
    "key_below",
    "key_of",
    "live",
    "restart",
    "settle",
    "stop",
]


def key_of(below: str | Sequence[str] | nu.Nu) -> nu.StrArg:
    """An exec's key from the chain below its run's cell, a literal or a term yielding a str."""
    if isinstance(below, nu.Nu):
        return below
    return exec_key(below)


def key_below(chain: nu.ListArg, depth: nu.IntArg, child: nu.StrArg) -> nu.Str:
    """The exec key of ``child`` of the cell at ``chain``, in a run whose own chain is ``depth`` long.

    What a plane's prog keys its children's execs by: the chain below the
    run's cell, then the child. Pure, no store read (``depth`` is
    ``len(Space.runs[run].cell)``, read by the caller).

    Args:
        chain: The chain of the cell whose child it is, root first (``Here.cell``).
        depth: The length of the run's own chain.
        child: The child's id.
    """
    return nu.Str(KEY_SEP).join(nu.List(chain)[depth:] + nu.List.of(child))


def _run_live(run: nu.StrArg) -> nu.Bool:
    """Whether the run has a row and has not ended. A read."""
    rows = Space.runs
    return nu.Bool(nu.If(rows.contains(run), rows[run].ended_at.exists().not_(), False))


def live(run: nu.StrArg, key: nu.StrArg) -> nu.Bool:
    """Whether the exec has a live attempt. A read: one point read."""
    ids = Space.execs[run].live
    return nu.Bool(nu.If(ids.exists(), ids.contains(key), False))


def begin(
    run: nu.StrArg,
    key: nu.StrArg,
    cell: nu.ListArg,
    *,
    version: nu.IntArg,
    ran: nu.StrArg,
    into: nu.Ref,
) -> nu.Nu:
    """A new attempt of the exec, by ``cell_body``: its facts reset, into the live set.

    Sets ``into`` to the minted attempt id, ``""`` when the run is gone or
    ended (nothing is written then: a cell of a killed run does not start).
    Keeps the control (``token``, ``stopped_at``). One commit. Cost: O(1),
    about 12 keys.

    Args:
        run: The run it executes in.
        key: Its key, the chain below the run's cell.
        cell: Its whole chain from root.
        version: The node's ``prog_version`` it loads.
        ran: The restart token it starts under.
        into: A ref set to the attempt id, or ``""``.
    """
    row = Space.execs[run].cells[key]
    sheet = Space.execs[run]

    def write(minted: nu.ObjectRef) -> nu.Nu:
        attempt = nu.Str(minted)
        return (
            row.cell.set(cell)
            >> row.node.set(nu.List(cell)[-1])
            >> row.version.set(version)
            >> row.attempt.set(attempt)
            >> row.ran.set(ran)
            >> row.out.set([])
            >> row.started_at.set(nustd.time.time())
            >> row.exit.erase()
            >> row.error.erase()
            >> row.interrupt_at.erase()
            >> row.ended_at.erase()
            >> sheet.live.set_item(key, True)
            >> sheet.failed.del_item(key, missing_ok=True)
            >> into.set(attempt)
        )

    return nu.IfDo(_run_live(run), nu.let(write, minted=MintId("x")), into.set(""))


def _ended(run: nu.StrArg, key: nu.StrArg, exit: nu.StrArg, error: nu.StrArg) -> nu.Nu:
    """The exec's live attempt ended: facts, out of the live set, a failure counted. Bare."""
    row = Space.execs[run].cells[key]
    sheet = Space.execs[run]
    counts = (nu.Str(exit) == EXIT_FAILED).and_(_run_live(run))
    return (
        row.exit.set(exit)
        >> row.error.set(error)
        >> row.ended_at.set(nustd.time.time())
        >> sheet.live.del_item(key, missing_ok=True)
        >> nu.IfDo(counts, sheet.failed.set_item(key, True))
    )


def end(
    run: nu.StrArg, key: nu.StrArg, attempt: nu.StrArg, exit: nu.StrArg, error: nu.StrArg = ""
) -> nu.Nu:
    """The attempt is over, by its ``cell_body``: ``ended_at``, ``exit``, ``error``.

    Only the attempt named: a replaced attempt, or one ended already (its
    run killed, say), writes nothing, so a late end never lands on a newer
    start. A ``failed`` end in a live run counts toward the run's failure.
    Cost: O(1), about 5 keys.

    Raises:
        Refused: An exit none of ``EXITS`` (a literal at build).
    """
    row = Space.execs[run].cells[key]
    mine = (row.attempt.fallback("") == attempt).and_(live(run, key))
    return exit_known(exit) >> nu.IfDo(mine, _ended(run, key, exit, error))


def settle(
    run: nu.StrArg,
    key: nu.StrArg,
    cell: nu.ListArg,
    *,
    version: nu.IntArg,
    ran: nu.StrArg,
    exit: nu.StrArg,
    error: nu.StrArg = "",
) -> nu.Nu:
    """End whatever runs of the exec, or record one that never began, with ``exit``.

    What a placement that lost its cell writes (its process died before or
    under ``cell_body``), and what the dispatcher writes for a run it kills
    or closes: a live attempt ends with ``exit``; an exec with no attempt
    for ``version`` and ``ran`` gets one, ended, so whoever waits on the
    live set sees it over. An attempt that ended already is kept. Cost:
    O(1), about 8 keys.
    """
    row = Space.execs[run].cells[key]
    current = (row.version.fallback(-1) == version).and_(row.ran.fallback("") == ran)
    fresh = (
        row.cell.set(cell)
        >> row.node.set(nu.List(cell)[-1])
        >> row.version.set(version)
        >> row.attempt.set("")
        >> row.ran.set(ran)
        >> row.out.set([])
        >> row.started_at.set(nustd.time.time())
        >> row.interrupt_at.erase()
        >> _ended(run, key, exit, error)
    )
    return exit_known(exit) >> nu.IfDo(
        live(run, key), _ended(run, key, exit, error), nu.IfDo(current.not_(), fresh)
    )


def interrupt(run: nu.StrArg, key: nu.StrArg) -> nu.Nu:
    """Ask the exec's current attempt to leave, cooperatively: ``interrupt_at = now``.

    A no-op on one not live. Cost: O(1), 1 key.

    Raises:
        Missing: No exec under that key.
    """
    cells = Space.execs[run].cells
    asked = nu.IfDo(live(run, key), cells[key].interrupt_at.set(nustd.time.time()))
    return row_known(cells, key, "exec") >> asked


def restart(run: nu.StrArg, key: nu.StrArg) -> nu.Nu:
    """Run one cell again in the run: a new restart token, the stop mark cleared. Cost: O(1), 2 keys.

    The prog's live reconcile is keyed by the token, so it cancels the
    cell's current attempt, if any, and starts a new one; the other cells
    run on. On a cell that has not run in the run yet, it starts as it
    would anyway. Writes the exec's control only; nothing checks the run:
    a web pane's restart falls back to a new run when its run is over
    (:func:`nuspace.web.restart_cell`).
    """
    row = Space.execs[run].cells[key]
    asked = Space.execs[run].asked_at.set(nustd.time.time())
    return row.token.set(MintId("t")) >> row.stopped_at.erase() >> asked


def stop(run: nu.StrArg, key: nu.StrArg) -> nu.Nu:
    """Stop one cell in the run: ``stopped_at = now``. Its attempt ends cooperatively.

    The cell leaves the prog's live set once its attempt is over, and stays
    out until :func:`restart`. A repeat keeps the first time. Cost: O(1),
    1 key.
    """
    now = nustd.time.time()
    return Space.execs[run].cells[key].stopped_at.init(now) >> Space.execs[run].asked_at.set(now)
