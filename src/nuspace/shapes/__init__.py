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
      exec                           plane_runs, cell_runs, workers, indexes.history, indexes.live

    State
      cells[id], planes[id], space                    program slots, by scope
      content_cells[kind].cells[id].entries[key]      content, kind first
      content_planes[kind].planes[id].entries[key]
      content_space[kind].entries[key]

A dict's value is a Shape, so each dynamic level that holds a container has
a named slot (``ids``, ``runs``, ``children``, ``cells``, ``planes``,
``entries``). Places and ops hide them from programs. Each collection has
the view that fits how it is read: dicts for point reads, FractionalIndexed
for a plane's entries, logs for append only lists, dicts of bool for live
sets, a ring for a cell run's output.

Each store is a :class:`Store` record (root, file, channel, init), declared
by the host for the core stores. The web device keeps its own stores and
shapes, in :mod:`nuspace.web.shapes`. Core never reads them.
"""

from .blob import Blobs, blobs
from .cell_run import OUT_CAP, CellRun
from .content import Content
from .exec import (
    EXIT_FAILED,
    EXIT_INTERRUPTED,
    EXIT_KILLED,
    EXIT_OK,
    EXITS,
    CellRunIds,
    Exec,
    ExecIndexes,
    History,
    Live,
    LiveIds,
    PlaneRunNode,
    PlaneRuns,
)
from .node import CELL, KINDS, NOOP, PLANE, ROOT, UNTITLED, Children, Entry, Node
from .plane_run import PlaneRun
from .space import FORMAT, Ids, Indexes, Info, LogIds, Removal, Space
from .state import (
    CellScope,
    KindCells,
    KindPlanes,
    PlaneScope,
    SpaceScope,
    State,
)
from .store import Store
from .worker import Worker


__all__ = [
    "CELL",
    "EXITS",
    "EXIT_FAILED",
    "EXIT_INTERRUPTED",
    "EXIT_KILLED",
    "EXIT_OK",
    "FORMAT",
    "KINDS",
    "NOOP",
    "OUT_CAP",
    "PLANE",
    "ROOT",
    "UNTITLED",
    "Blobs",
    "CellRun",
    "CellRunIds",
    "CellScope",
    "Children",
    "Content",
    "Entry",
    "Exec",
    "ExecIndexes",
    "History",
    "Ids",
    "Indexes",
    "Info",
    "KindCells",
    "KindPlanes",
    "Live",
    "LiveIds",
    "LogIds",
    "Node",
    "PlaneRun",
    "PlaneRunNode",
    "PlaneRuns",
    "PlaneScope",
    "Removal",
    "Space",
    "SpaceScope",
    "State",
    "Store",
    "Worker",
    "blobs",
]
