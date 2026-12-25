"""The root shape of the ``Space`` store, flat by id. What it holds of a cell is in :mod:`.cell`.

::

    Space
    ├── info                        format, created_at
    ├── nodes[id]                   name, cls, attributes[name]
    ├── entries[id]                 children[child id], in order
    ├── content[id]                 spec, version, args
    ├── indexes
    │   ├── parents[id]             the id of its parent
    │   ├── by_name[id]             ids[name of a child], the id of that child
    │   ├── by_spec[spec]           ids[id]
    │   └── detached[id]
    │
    ├── runs[run id]                cell, spec, version, args, started_at, ended_at, exit, error
    ├── run_children[run id]        ids[run id], in order
    └── run_indexes
        ├── parents[run id]         the id of the run that started it
        └── by_cell[id]             ids[run id], in order

The id of a cell is the key of ``nodes``, ``entries`` and ``content``, and the id
of a run that of ``runs`` and ``run_children``. No record repeats it.
"""

from __future__ import annotations

import nu
import nustd.kv as kv

from .cell import ChildIds, Content, Indexes, Node
from .run import RunIds, RunIndexes, RunRecord


__all__ = ["FORMAT", "ROOT", "Info", "Space"]


#: The store layout. A store of another format is refused.
FORMAT = 3

#: The id of the root cell.
ROOT = "root"


class Info(nu.Shape):
    """About the space as a whole."""

    format = kv.IntRef.slot()
    created_at = kv.FloatRef.slot()


class Space(nu.Shape):
    """The root shape, and the tag its store is bound under."""

    info = kv.ShapeRef.slot(Info)
    #: By cell id.
    nodes = kv.DictRef.slot(Node)
    #: By the id of the parent. Every cell has a row, also one with no children.
    entries = kv.DictRef.slot(ChildIds)
    #: By cell id. Only cells that have one.
    content = kv.DictRef.slot(Content)
    indexes = kv.ShapeRef.slot(Indexes)
    #: By run id.
    runs = kv.DictRef.slot(RunRecord)
    #: By run id: the runs it started. Every run has a row.
    run_children = kv.DictRef.slot(RunIds)
    run_indexes = kv.ShapeRef.slot(RunIndexes)
