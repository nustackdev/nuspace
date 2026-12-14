"""Runs and execs: what the kernel dispatched, and each cell executing inside it.

Two sheets, like a process table and the threads in each process:

- **runs**, ``Space.runs[id]``: one :class:`Run` per kernel-dispatched run
  (``run.add``: ``/.init``, a slot's plane, a boot-list plane, an agent's
  cell). No parent: what a prog does with its cells inside a run is not a run.
- **execs**, ``Space.execs[run]``: one :class:`Exec` per cell executing
  inside a run, written by ``cell_body``, keyed by the chain below the
  run's cell (:func:`exec_key`). A linked cell, or a plane nested twice,
  shows up under two keys in one run.

::

    Space
      runs[run]                            Run: cell chain, version, by, env, carrier, times, exit, out
      execs[run]
        cells[key]                         Exec: node, version, token, attempt, times, exit, out
        live[key]                          execs running now
        failed[key]                        execs whose latest attempt failed
        asked_at                           the last restart or stop asked
      run_indexes
        history[node].ids[run]             a node's runs, in add order
        live[run]                          runs asked for and not ended
        live_by_node[node].ids[run]        a node's live runs
        live_by[by].ids[run]               the live runs one asker added

State never lives here: runs of one node, sequential or parallel, share
its state (``Space.nodes`` has the node, ``State.nodes`` its state).

Records hold their own facts; every list is an index, written in the same
commit as the record change it mirrors. Nothing here is iterated whole:
live questions read ``live``, history questions one node's list.
"""

from __future__ import annotations

import nu
import nustd.kv


__all__ = [
    "EXITS",
    "EXIT_CANCELLED",
    "EXIT_FAILED",
    "EXIT_INTERRUPTED",
    "EXIT_KILLED",
    "EXIT_LOST",
    "EXIT_OK",
    "EXIT_REVOKED",
    "KEY_SEP",
    "OUT_CAP",
    "Exec",
    "ExecIds",
    "Run",
    "RunExecs",
    "RunIds",
    "RunIndexes",
    "exec_key",
]


#: It returned. For a run, no exec's latest attempt in it failed.
EXIT_OK = "ok"

#: It raised, or the process under it died.
EXIT_FAILED = "failed"

#: Somebody asked: an interrupt, a stop, a removal, a restart.
EXIT_INTERRUPTED = "interrupted"

#: Cancelled where it stood, by the pool, without asking.
EXIT_CANCELLED = "cancelled"

#: Torn down: its ``kill_at`` passed.
EXIT_KILLED = "killed"

#: Ended before it started: a stop or a kill on a pending run.
EXIT_REVOKED = "revoked"

#: Left live by a kernel that is gone: the startup sweep's.
EXIT_LOST = "lost"

#: How a run or an exec ended. Tells a crash from a request.
EXITS = (
    EXIT_OK,
    EXIT_FAILED,
    EXIT_INTERRUPTED,
    EXIT_CANCELLED,
    EXIT_KILLED,
    EXIT_REVOKED,
    EXIT_LOST,
)

#: How many output lines a run or an exec keeps: past it the oldest drop.
OUT_CAP = 200

#: What joins the ids of an exec's chain below its run's cell into its key.
KEY_SEP = "/"


def exec_key(below: nu.StrArg | nu.ListArg[str]) -> nu.Str:
    """An exec's key from the chain below its run's cell: the ids joined by ``/``.

    A direct child of the run's cell is its own id, given bare or as a list
    of one. Ids are key chars, so the key reads back unambiguously.
    """
    return nu.Str(nu.If(nu.IsInstance(below, str), below, nu.Str(KEY_SEP).join(below)))


class Run(nu.Shape):
    """One kernel-dispatched run at ``Space.runs[id]``. Its own facts only.

    ``cell`` is the chain of node ids from root to what it runs (the last
    one is the node), so relative paths and ``..`` follow the way it was
    reached. ``version`` is the node's ``prog_version`` when it was asked
    for. ``by`` says who asked (a slot, ``/.init``, an agent, a test).
    ``env`` is a plain dict like environment variables, read by selector entries.
    ``carrier`` is the pool handle the dispatcher hosts it on (reap, kill).

    Lifecycle, one slot per step. Asked for, written by ops: ``created_at``,
    ``interrupt_at`` (the last interrupt asked), ``kill_at`` (when it must
    be dead, the earliest wins). Observed: ``started_at`` (the dispatcher),
    ``ended_at``, ``exit`` (one of :data:`EXITS`), ``error``, written by
    the run itself or by whoever killed it.

    ``out`` is the output of the run's own prog, a ring of the last
    :data:`OUT_CAP` ``[ts, stream, text]`` entries.
    """

    cell = nustd.kv.PrimitiveListRef.slot()
    version = nustd.kv.IntRef.slot()
    by = nustd.kv.StrRef.slot()
    env = nustd.kv.PrimitiveDictRef.slot()
    carrier = nustd.kv.PrimitiveDictRef.slot()
    exit = nustd.kv.StrRef.slot()
    error = nustd.kv.StrRef.slot()
    out = nustd.kv.RingRef.slot(list, capacity=OUT_CAP)
    created_at = nustd.kv.FloatRef.slot()
    started_at = nustd.kv.FloatRef.slot()
    interrupt_at = nustd.kv.FloatRef.slot()
    kill_at = nustd.kv.FloatRef.slot()
    ended_at = nustd.kv.FloatRef.slot()


class Exec(nu.Shape):
    """One cell executing inside a run: ``Space.execs[run].cells[key]``.

    ``cell`` is its whole chain from root, ``node`` the node it runs.
    One record per key: an attempt (a start of ``cell_body``) overwrites
    the facts of the one before, so it always reads the latest.

    The attempt, written by ``cell_body``: ``attempt`` (minted per start,
    so a late end of a replaced attempt writes nothing), ``version`` (the
    node's ``prog_version`` it loaded), ``ran`` (the restart token it
    started under), ``started_at``, ``ended_at``, ``exit``, ``error``,
    ``out``.

    The control, written by ops and kept across attempts: ``token`` (the
    restart token: bumped, the prog's reconcile restarts just this cell),
    ``stopped_at`` (stopped: the cell leaves the live set until a restart
    clears it), ``interrupt_at`` (an interrupt asked of the current attempt).
    """

    cell = nustd.kv.PrimitiveListRef.slot()
    node = nustd.kv.StrRef.slot()
    version = nustd.kv.IntRef.slot()
    attempt = nustd.kv.StrRef.slot()
    ran = nustd.kv.StrRef.slot()
    token = nustd.kv.StrRef.slot()
    exit = nustd.kv.StrRef.slot()
    error = nustd.kv.StrRef.slot()
    out = nustd.kv.RingRef.slot(list, capacity=OUT_CAP)
    started_at = nustd.kv.FloatRef.slot()
    interrupt_at = nustd.kv.FloatRef.slot()
    stopped_at = nustd.kv.FloatRef.slot()
    ended_at = nustd.kv.FloatRef.slot()


class RunExecs(nu.Shape):
    """One run's execs: ``Space.execs[run]``.

    ``cells`` holds every exec by key; ``live`` the ones running now;
    ``failed`` the ones whose latest attempt failed (not empty when the run
    ends: it ends ``failed``). ``asked_at`` is the last restart or stop
    asked of one of them, one key the prog's reconcile watches.
    """

    cells = nustd.kv.DictRef.slot(Exec)
    live = nustd.kv.DictRef.slot(bool)
    failed = nustd.kv.DictRef.slot(bool)
    asked_at = nustd.kv.FloatRef.slot()


class RunIds(nu.Shape):
    """One node's runs: ``...[node].ids[run]``, in the order they were added."""

    ids = nustd.kv.LogDictRef.slot(bool)


class ExecIds(nu.Shape):
    """One keyed live set: ``...[node].ids[run]``."""

    ids = nustd.kv.DictRef.slot(bool)


class RunIndexes(nu.Shape):
    """``Space.run_indexes``: how runs relate to nodes, and what runs now.

    - ``history[node].ids``: every run of a node, in add order (``.last()``
      is the newest, one seek). Never cleared.
    - ``live``: every run asked for and not ended: what the dispatcher
      follows per run, what the startup sweep reads, home's Now and Recent.
    - ``live_by_node[node].ids``: a node's live runs (``any_live``,
      ``on_live_change``).
    - ``live_by[by].ids``: the live runs one asker added (``Run.by``:
      ``nav``, ``init``), so an asker finds its own without reading every
      live run (``live_by``).
    """

    history = nustd.kv.DictRef.slot(RunIds)
    live = nustd.kv.DictRef.slot(bool)
    live_by_node = nustd.kv.DictRef.slot(ExecIds)
    live_by = nustd.kv.DictRef.slot(ExecIds)
