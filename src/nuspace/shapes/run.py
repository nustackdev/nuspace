"""Tickets and runs: what was asked, and every execution, top level and children alike.

Two sheets:

- **tickets**, ``Space.tickets[id]``: one :class:`Ticket` per ask of the
  kernel (``run.add``: ``/.init``, a slot's plane, a boot-list plane, an
  agent's cell). Written once, never rewritten: the ask as it was made.
- **runs**, ``Space.runs[id]``: one :class:`Run` per execution. A
  top-level Run shares its ticket's id and is managed by the kernel; a
  child Run is a cell a parent's prog runs, managed by that prog, found
  under its parent by cell (``children``). Restart is a new attempt on the
  same Run, at every level: no restart makes a record.

::

    Space
      tickets[id]                          Ticket: parent, node, version, requested_at
      runs[id]                             Run: entry, placement, attempt, attempts, control
        children[cell]                     the child Run of a cell under this Run
        live_children[cell]                children whose attempt is live
        failed_children[cell]              children whose latest attempt failed
      run_indexes                          top-level Runs only
        history[node].ids[run]             a node's Runs, in add order
        live[run]                          Runs asked for and not ended
        live_by_node[node].ids[run]        a node's live Runs
        live_by[by].ids[run]               the live Runs one asker added

State never lives here: runs of one node, sequential or parallel, share
its state (``Space.nodes`` has the node, ``State.nodes`` its state).

Records hold their own facts; every list is an index, written in the same
commit as the record change it mirrors. Nothing here is iterated whole:
live questions read ``live`` or a parent's ``live_children``, history
questions one node's list.
"""

from __future__ import annotations

import nu
import nustd.kv


__all__ = [
    "ATTEMPTS_CAP",
    "EXITS",
    "EXIT_CANCELLED",
    "EXIT_FAILED",
    "EXIT_INTERRUPTED",
    "EXIT_KILLED",
    "EXIT_LOST",
    "EXIT_OK",
    "EXIT_REVOKED",
    "MANAGER_KERNEL",
    "MANAGER_PROG",
    "OUT_CAP",
    "STATES",
    "STATE_ENDED",
    "STATE_PENDING",
    "STATE_RUNNING",
    "LiveIds",
    "Run",
    "RunIds",
    "RunIndexes",
    "Ticket",
]


#: It returned.
EXIT_OK = "ok"

#: It raised, or the process under it died.
EXIT_FAILED = "failed"

#: Somebody asked: an interrupt, a stop, a removal, a restart.
EXIT_INTERRUPTED = "interrupted"

#: Cancelled where it stood, by the pool, without asking.
EXIT_CANCELLED = "cancelled"

#: Torn down: its ``kill_at`` passed.
EXIT_KILLED = "killed"

#: Ended before it started: a stop or a kill on a pending Run.
EXIT_REVOKED = "revoked"

#: Left live by a kernel that is gone: the startup sweep's.
EXIT_LOST = "lost"

#: How an attempt ended. Tells a crash from a request.
EXITS = (
    EXIT_OK,
    EXIT_FAILED,
    EXIT_INTERRUPTED,
    EXIT_CANCELLED,
    EXIT_KILLED,
    EXIT_REVOKED,
    EXIT_LOST,
)

#: No live attempt and one is wanted: fresh, mid restart, or restarted after it ended.
STATE_PENDING = "pending"

#: An attempt began and has not ended.
STATE_RUNNING = "running"

#: No live attempt and none wanted. A top-level Run is out of the live indexes.
STATE_ENDED = "ended"

#: Where a Run stands, one rule at every level.
STATES = (STATE_PENDING, STATE_RUNNING, STATE_ENDED)

#: The manager of a top-level Run: the kernel hosts it on a carrier of its pool.
MANAGER_KERNEL = "kernel"

#: The manager of a child Run: its parent's prog places it.
MANAGER_PROG = "prog"

#: How many output lines a Run keeps: past it the oldest drop.
OUT_CAP = 200

#: How many past attempts a Run keeps, ``[attempt, started_at, ended_at, exit]`` each.
ATTEMPTS_CAP = 20


class Ticket(nu.Shape):
    """One ask of the kernel at ``Space.tickets[id]``: the entry it runs and when.

    ``parent`` and ``node`` name the entry (the plane it sits in, ``root``
    for a top-level plane, and the node it runs). ``version`` is the node's
    ``prog_version`` when it was asked, ``requested_at`` when. Written once
    by ``run.add``, in the commit that makes the top-level Run of the same
    id; never rewritten, never deleted. The Run's own ``parent`` may move
    after a transfer; the ticket's does not.
    """

    parent = nustd.kv.StrRef.slot()
    node = nustd.kv.StrRef.slot()
    version = nustd.kv.IntRef.slot()
    requested_at = nustd.kv.FloatRef.slot()


class Run(nu.Shape):
    """One execution at ``Space.runs[id]``, top level and children alike. Its own facts only.

    Identity: ``parent`` and ``node``, the entry it runs (its chain is
    derived from them, never stored); ``parent_run``, the Run it is a
    child of (``""`` at top level); ``root``, its top-level Run (its own
    id at top level); ``created_at``. Top level only: ``by`` (who asked:
    a slot, ``/.init``, an agent, a test) and ``env`` (a plain dict like
    environment variables, read by selector entries); a child reads them
    on ``runs[root]``, one hop.

    Placement: ``manager`` (:data:`MANAGER_KERNEL` or :data:`MANAGER_PROG`) and
    ``carrier``, the pool handle whoever placed it wrote (empty in
    process).

    The attempt, written by its body (``begin``) and its end: ``attempt``
    (minted per begin, so a late end of a replaced attempt writes
    nothing), ``version`` (the ``prog_version`` it loaded), ``ran`` (the
    restart token it began under), ``state`` (one of :data:`STATES`),
    ``exit`` (one of :data:`EXITS`), ``error``, ``out`` (a ring of the last
    :data:`OUT_CAP` ``[ts, stream, text]`` entries), ``started_at``,
    ``ended_at``. ``attempts`` keeps the last :data:`ATTEMPTS_CAP` ended
    attempts, ``[attempt, started_at, ended_at, exit]``, oldest first.

    The control, written by ops and kept across attempts: ``token`` (the
    restart token: bumped, the manager starts a new attempt),
    ``stopped_at`` (stopped until a restart), ``interrupt_at`` (an
    interrupt asked of the current attempt), ``kill_at`` (top level only:
    when its carrier must be dead, the earliest wins).

    Children: ``children[cell]`` the child Run of a cell under this one,
    never re-pointed; ``live_children`` the cells whose attempt is live;
    ``failed_children`` the cells whose latest attempt failed.
    """

    parent = nustd.kv.StrRef.slot()
    node = nustd.kv.StrRef.slot()
    parent_run = nustd.kv.StrRef.slot()
    root = nustd.kv.StrRef.slot()
    created_at = nustd.kv.FloatRef.slot()
    by = nustd.kv.StrRef.slot()
    env = nustd.kv.PrimitiveDictRef.slot()
    manager = nustd.kv.StrRef.slot()
    carrier = nustd.kv.PrimitiveDictRef.slot()
    attempt = nustd.kv.StrRef.slot()
    version = nustd.kv.IntRef.slot()
    ran = nustd.kv.StrRef.slot()
    state = nustd.kv.StrRef.slot()
    exit = nustd.kv.StrRef.slot()
    error = nustd.kv.StrRef.slot()
    out = nustd.kv.RingRef.slot(list, capacity=OUT_CAP)
    started_at = nustd.kv.FloatRef.slot()
    ended_at = nustd.kv.FloatRef.slot()
    attempts = nustd.kv.RingRef.slot(list, capacity=ATTEMPTS_CAP)
    token = nustd.kv.StrRef.slot()
    stopped_at = nustd.kv.FloatRef.slot()
    interrupt_at = nustd.kv.FloatRef.slot()
    kill_at = nustd.kv.FloatRef.slot()
    children = nustd.kv.DictRef.slot(str)
    live_children = nustd.kv.DictRef.slot(bool)
    failed_children = nustd.kv.DictRef.slot(bool)


class RunIds(nu.Shape):
    """One node's Runs: ``...[node].ids[run]``, in the order they were added."""

    ids = nustd.kv.LogDictRef.slot(bool)


class LiveIds(nu.Shape):
    """One keyed live set: ``...[node].ids[run]``."""

    ids = nustd.kv.DictRef.slot(bool)


class RunIndexes(nu.Shape):
    """``Space.run_indexes``: how top-level Runs relate to nodes, and what runs now.

    Top level only: a child is indexed under its parent (``children``,
    ``live_children``, ``failed_children``), never here.

    - ``history[node].ids``: every top-level Run of a node, in add order
      (``.last()`` is the newest, one seek). Never cleared.
    - ``live``: every top-level Run asked for and not ended (``pending`` or
      ``running``): what the dispatcher follows per Run, what the startup
      sweep reads, home's Now and Recent.
    - ``live_by_node[node].ids``: a node's live Runs (``any_live``,
      ``on_live_change``).
    - ``live_by[by].ids``: the live Runs one asker added (``Run.by``:
      ``nav``, ``init``), so an asker finds its own without reading every
      live Run (``live_by``).
    """

    history = nustd.kv.DictRef.slot(RunIds)
    live = nustd.kv.DictRef.slot(bool)
    live_by_node = nustd.kv.DictRef.slot(LiveIds)
    live_by = nustd.kv.DictRef.slot(LiveIds)
