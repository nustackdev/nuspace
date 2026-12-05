"""The store layout: one entity per file, every op starts from a root here.

Imports ``nu``, ``nustd`` and the specs registry (a content kind's name),
nothing else of nuspace, so everything reads it and it reads nothing back. Two roots, each its own store and tag:
:class:`Space`, what the space is (``store/space.db``), and :class:`State`,
what programs keep (``store/state.db``). Only ids cross between them::

    Space
      info                           format, path, created_at, opened_at
      nodes[id]                      Node: kind, prog, fabrics, classes, system, icon, meta,
                                     prog_version, version, spec, created/modified_at
      entries[container].children[node]
                                     Entry: name, removed_at; ordered (the position)
      indexes                        by_node[n].ids, by_name[c].ids, by_spec[s].ids
      removed[<container>/<node>]    Removal: the removal log, oldest first
      runs[run]                      Run: cell chain, version, by, env, carrier, times, exit, out
      execs[run]                     cells[key] (Exec), live[key], failed[key]
      run_indexes                    history[node].ids, live, live_by_node[node].ids

    State
      nodes[id]                                       program slots, per node (root: the space's)
      entities_by_kind[kind].nodes[id].entries[key]   content, kind first

A dict's value is a Shape, so each dynamic level that holds a container has
a named slot (``ids``, ``runs``, ``children``, ``nodes``, ``entries``).
Cells and ops hide them from programs. Each collection has the view that
fits how it is read: dicts for point reads, FractionalIndexed
for a plane's entries, logs for append only lists, dicts of bool for live
sets, a ring for a run's or an exec's output.

Each store is a :class:`Store` record (root, file, channel, init), declared
by the host for the core stores. The web device keeps its own stores and
shapes, in :mod:`nuspace.web.shapes`. Core never reads them.
"""

from .blob import Blobs, blobs
from .content import Content
from .node import CELL, KINDS, NOOP, PLANE, ROOT, UNTITLED, Children, Entry, Node
from .run import (
    EXIT_CANCELLED,
    EXIT_FAILED,
    EXIT_INTERRUPTED,
    EXIT_KILLED,
    EXIT_LOST,
    EXIT_OK,
    EXIT_REVOKED,
    EXITS,
    OUT_CAP,
    Exec,
    ExecIds,
    Run,
    RunExecs,
    RunIds,
    RunIndexes,
    exec_key,
)
from .space import FORMAT, Ids, Indexes, Info, LogIds, Removal, Space
from .state import KindNodes, NodeState, State
from .store import Store


__all__ = [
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
    "NOOP",
    "OUT_CAP",
    "PLANE",
    "ROOT",
    "UNTITLED",
    "Blobs",
    "Children",
    "Content",
    "Entry",
    "Exec",
    "ExecIds",
    "Ids",
    "Indexes",
    "Info",
    "KindNodes",
    "LogIds",
    "Node",
    "NodeState",
    "Removal",
    "Run",
    "RunExecs",
    "RunIds",
    "RunIndexes",
    "Space",
    "State",
    "Store",
    "blobs",
    "exec_key",
]
