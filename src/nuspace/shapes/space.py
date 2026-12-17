"""Space: the root of ``space.db``, what the space is. Info, nodes, entries, indexes, removals, tickets, runs."""

from __future__ import annotations

import nu
import nustd.kv

from .node import Children, Node
from .run import Run, RunIndexes, Ticket


__all__ = ["FORMAT", "Ids", "Indexes", "Info", "LogIds", "OrderedIds", "Removal", "Space"]


#: The store layout this nuspace reads and writes. Written at create; a
#: space of another format is refused at open. No converter: format 1 kept
#: planes and cells as two row kinds, format 2 kept runs and the execs
#: inside each, format 3 keeps tickets and one Run shape at every level.
FORMAT = 3


class Info(nu.Shape):
    """``Space.info``: about the space as a whole.

    ``format`` is the store layout number (:data:`FORMAT`), ``created_at``
    when the space was made and ``throwaway`` whether it was made to be
    removed at close (``nuspace run --tmp``), all written once, at create.
    A space made before ``throwaway`` existed has none: read it with
    ``.fallback(False)``. ``path`` (the space dir) and ``opened_at`` are
    rewritten at every open.
    """

    format = nustd.kv.IntRef.slot()
    path = nustd.kv.StrRef.slot()
    created_at = nustd.kv.FloatRef.slot()
    throwaway = nustd.kv.BoolRef.slot()
    opened_at = nustd.kv.FloatRef.slot()


class Ids(nu.Shape):
    """One keyed level of an index: ``...[x].ids``, what the index holds for ``x``."""

    ids = nustd.kv.DictRef.slot(str)


class LogIds(nu.Shape):
    """One keyed level of an index kept in the order its ids were added: ``...[x].ids``."""

    ids = nustd.kv.LogDictRef.slot(bool)


class OrderedIds(nu.Shape):
    """One keyed level of an index kept in sibling order: ``...[x].ids``."""

    ids = nustd.kv.OrderedDictRef.slot(bool)


class Indexes(nu.Shape):
    """``Space.indexes``: what finds a node or an entry without a scan.

    Written in the same commit as the records they mirror. Nested keys, one
    level per key part:

    - ``by_node[node].ids[container]``: the containers a node has an entry
      in, live and stamped, oldest first. A plane has one, a cell one per
      plane it sits in: its parents, its link count, the way up to root.
    - ``by_name[container].ids[name]``: the node a live entry names. The
      path walk takes one get per segment; the name check on add, rename,
      transfer, restore and link is one get.
    - ``by_spec[spec].ids[node]``: the nodes made from a spec, oldest first.
      ``.last()`` is the newest, one seek (what ``--with`` opens).
    - ``planes[node]``, ``cells[node]``: every plane and every cell ever
      added, in creation order, appended by the add (root is in neither).
      Paged both ways: ``keys(after=)`` oldest first, ``reversed_keys(before=)``
      newest first. Append only: nodes are stamped, never deleted.
    - ``child_planes[plane].ids``: a plane's live child planes, in the
      order their entries hold, so a tree reads a branch without walking
      its cells. Written by a plane's add, move, transfer, remove and
      restore (a cell's ops never change it). Kept together with the
      entries' counts (``Children.cell_count``, ``.plane_count``): a space
      made before either gets both from its first kernel start
      (``nuspace.shapes.stores.backfill``), and until then every write to
      them is skipped and readers walk the entries.
    """

    by_node = nustd.kv.DictRef.slot(LogIds)
    by_name = nustd.kv.DictRef.slot(Ids)
    by_spec = nustd.kv.DictRef.slot(LogIds)
    planes = nustd.kv.LogDictRef.slot(bool)
    cells = nustd.kv.LogDictRef.slot(bool)
    child_planes = nustd.kv.DictRef.slot(OrderedIds)


class Removal(nu.Shape):
    """One removal in ``Space.removed``: the entry stamped, by its two ids."""

    container = nustd.kv.StrRef.slot()
    node = nustd.kv.StrRef.slot()


class Space(nu.Shape):
    """The root of ``space.db``, and its store's tag.

    ``nodes`` is flat by id, so any node is one read away. ``entries``
    places nodes in planes, by container then node, in order (the tree, and
    a cell's links). :data:`~nuspace.shapes.node.ROOT` is the root plane
    ``/``. Nothing is deleted: a removal stamps the entry it went through
    and logs it in ``removed``, keyed ``<container>/<node>``, oldest first,
    in the same commit (a restore takes the log entry back). ``tickets``
    holds every ask of the kernel, ``runs`` every execution, top level and
    children alike, ``run_indexes`` what relates top-level Runs to nodes
    (:mod:`.run`).

    kv refs find their navigator by root shape class, so this class is the
    tag ``space.db`` is bound under. What programs keep is in the other
    store, under :class:`~nuspace.shapes.state.State`. Only ids cross.
    """

    info = nustd.kv.ShapeRef.slot(Info)
    nodes = nustd.kv.DictRef.slot(Node)
    entries = nustd.kv.DictRef.slot(Children)
    indexes = nustd.kv.ShapeRef.slot(Indexes)
    removed = nustd.kv.LogDictRef.slot(Removal)
    tickets = nustd.kv.DictRef.slot(Ticket)
    runs = nustd.kv.DictRef.slot(Run)
    run_indexes = nustd.kv.ShapeRef.slot(RunIndexes)
