"""The store layout: one entity per file, every op starts from a root here.

Imports ``nu`` and ``nustd``, nothing else of nuspace, so everything reads it
and it reads nothing back. Two roots, each its own store and tag:
:class:`Space`, what the space is (``store/space.db``), and :class:`State`,
what programs keep (``store/state.db``). Only ids cross between them::

    Space
      info                           format, path, created_at, throwaway, opened_at
      nodes[id]                      Node: kind, prog, fabrics, classes, system, icon, meta,
                                     prog_version, version, spec, created/modified_at
      entries[container]             Children: children[node], cell_count, plane_count
                                     Entry: name, removed_at; ordered (the position)
      indexes                        by_node[n].ids, by_name[c].ids, by_spec[s].ids,
                                     child_planes[c].ids
      removed[<container>/<node>]    Removal: the removal log, oldest first
      tickets[id]                    Ticket: parent, node, version, requested_at
      runs[id]                       Run: entry, parent_run, root, by, env, carrier, attempt,
                                     state, exit, out, attempts, control; children[cell],
                                     live_children[cell], failed_children[cell]
      run_indexes                    top-level Runs: history[node].ids, live,
                                     live_by_node[node].ids, live_by[by].ids

    State
      nodes[id]                      a node's own State (root: the space's)
      entities[kind][node][key]      root Entities, kind first

In Space a dict's value is a Shape, so each dynamic level that holds a
container has a named slot (``ids``, ``runs``, ``children``). State's Entity
levels are declared ``object`` and named as containers where used
(:mod:`nuspace.shapes.state`). Cells and ops hide both from programs.
Each collection has the view that fits how it is read: dicts for point
reads, FractionalIndexed for a plane's entries, logs for append only lists
and State's levels, dicts of bool for live sets, rings for a Run's output
and its past attempts.

Each store is a :class:`Store` record (root, file, channel, init), declared
by the host for the core stores. The web device keeps its own stores and
shapes, in :mod:`nuspace.web.shapes`. Core never reads them.
"""

from .blob import Blobs, blobs
from .node import CELL, KINDS, NOOP, PLANE, ROOT, UNTITLED, Children, Entry, Node
from .run import (
    ATTEMPTS_CAP,
    EXIT_CANCELLED,
    EXIT_FAILED,
    EXIT_INTERRUPTED,
    EXIT_KILLED,
    EXIT_LOST,
    EXIT_OK,
    EXIT_REVOKED,
    EXITS,
    MANAGER_KERNEL,
    MANAGER_PROG,
    OUT_CAP,
    STATE_ENDED,
    STATE_PENDING,
    STATE_RUNNING,
    STATES,
    LiveIds,
    Run,
    RunIds,
    RunIndexes,
    Ticket,
)
from .space import FORMAT, Ids, Indexes, Info, LogIds, OrderedIds, Removal, Space
from .state import NodeState, State
from .store import Store


__all__ = [
    "ATTEMPTS_CAP",
    "CELL",
    "EXITS",
    "EXIT_CANCELLED",
    "EXIT_FAILED",
    "EXIT_INTERRUPTED",
    "EXIT_KILLED",
    "EXIT_LOST",
    "EXIT_OK",
    "EXIT_REVOKED",
    "FORMAT",
    "KINDS",
    "MANAGER_KERNEL",
    "MANAGER_PROG",
    "NOOP",
    "OUT_CAP",
    "PLANE",
    "ROOT",
    "STATES",
    "STATE_ENDED",
    "STATE_PENDING",
    "STATE_RUNNING",
    "UNTITLED",
    "Blobs",
    "Children",
    "Entry",
    "Ids",
    "Indexes",
    "Info",
    "LiveIds",
    "LogIds",
    "Node",
    "NodeState",
    "OrderedIds",
    "Removal",
    "Run",
    "RunIds",
    "RunIndexes",
    "Space",
    "State",
    "Store",
    "Ticket",
    "blobs",
]
