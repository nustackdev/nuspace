"""The store layout: one entity per file, every op starts from a root here.

Imports ``nu`` and ``nustd``, nothing else of nuspace, so everything reads it
and it reads nothing back. Two roots, each its own store and tag:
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
      nodes[id]                      a node's own State (root: the space's)
      entities[kind][node][key]      root Entities, kind first

In Space a dict's value is a Shape, so each dynamic level that holds a
container has a named slot (``ids``, ``runs``, ``children``). State's Entity
levels are declared ``object`` and named as containers where used
(:mod:`nuspace.shapes.state`). Cells and ops hide both from programs.
Each collection has the view that fits how it is read: dicts for point
reads, FractionalIndexed for a plane's entries, logs for append only lists
and State's levels, dicts of bool for live sets, a ring for a run's or an
exec's output.

The space's text index over State, :data:`Search`, and the ref marking a
string for it, :class:`IndexedStrRef`, are in :mod:`nuspace.shapes.search`.

Each store is a :class:`Store` record (root, file, channel, init), declared
by the host for the core stores. The web device keeps its own stores and
shapes, in :mod:`nuspace.web.shapes`. Core never reads them.
"""

from .blob import Blobs, blobs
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
from .search import IndexedStrRef, Search
from .space import FORMAT, Ids, Indexes, Info, LogIds, Removal, Space
from .state import NodeState, State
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
    "Entry",
    "Exec",
    "ExecIds",
    "Ids",
    "IndexedStrRef",
    "Indexes",
    "Info",
    "LogIds",
    "Node",
    "NodeState",
    "Removal",
    "Run",
    "RunExecs",
    "RunIds",
    "RunIndexes",
    "Search",
    "Space",
    "State",
    "Store",
    "blobs",
    "exec_key",
]
