"""Node and Entry: how cells are stored, like inodes and directory entries.

One building block, the cell. A plane is a cell that holds others (a
container). Stored as two records:

- :class:`Node` at ``Space.nodes[id]``: everything a cell is except its
  name. Its kind, ``plane`` or ``cell``, is fixed at creation.
- :class:`Entry` at ``Space.entries[container].children[node]``: a node
  inside a plane, with its name, its place, and its removal stamp. Keyed by
  ``(container, node)``, nested.

The root plane :data:`ROOT` (``/``) sits inside nothing: it is a container
in entries, never the one contained, so it has no name. Planes form a strict
tree (one entry each); a cell may sit in several planes, at most once per
plane (hard links).

Engineering words only: programs and the UI say cell and plane, and reach
nodes through :class:`~nuspace.cell.Cell`.
"""

from __future__ import annotations

import nu
import nustd.kv


__all__ = [
    "CELL",
    "KINDS",
    "NOOP",
    "PLANE",
    "ROOT",
    "UNTITLED",
    "Children",
    "Entry",
    "Node",
]


#: The root plane's id, ``/``. A real plane, made at init with the stores'
#: fixed containers. It is system (no remove, no transfer), its prog a noop,
#: and it has no entry: nothing contains it, so it has no name.
ROOT = "root"

#: A container: holds cells and planes, in order. Its prog runs over its children.
PLANE = "plane"

#: A leaf: a program, in one plane or several.
CELL = "cell"

#: The two kinds of node, fixed at creation.
KINDS = (PLANE, CELL)

#: The root's prog: it does nothing. Every plane has a prog, root included.
NOOP = "def out():\n    return nu.Noop()\n"

#: What a list or a header shows for the root, which has no name.
UNTITLED = "Untitled"


class Node(nu.Shape):
    """One node at ``Space.nodes[id]``: everything a cell is except its name.

    Identity: the id is the row's key and never changes: a slug minted by
    the add (``quiet-breeze-k3XaPq``), whatever the kind. Key order means
    nothing; creation order is ``Space.indexes.planes`` and ``.cells``.
    ``kind`` is :data:`PLANE` or :data:`CELL`, fixed at creation.

    ``prog`` is its source: a cell's program, a plane's program over its
    children (mandatory for a plane). ``fabrics`` lists the fabrics the
    prog uses (only ``"ui"`` is detected for now), worked out from the prog
    in the same commit. ``prog_version`` counts prog writes: a run records
    the one it started with.

    ``classes`` tag what it is, for selectors. ``system`` protects it: remove
    and transfer refuse it. ``icon`` is ``lucide:<name>``, ``emoji:<char>``,
    ``gricon:<seed>`` or ``""`` (the UI draws the gricon of the id). ``spec`` names the spec it was made from, ``""`` for none.
    ``meta`` is free for programs; nuspace never reads it.

    Lifecycle: ``created_at`` is written once, ``modified_at`` on writes to
    the node's own slots only: a rename or transfer writes the entry, not
    the node. Removal lives on the entry, never here: a node is never
    deleted.

    Its state is in the State store, under its id.
    """

    kind = nustd.kv.StrRef.slot()
    prog = nustd.kv.MSourceRef.slot()
    fabrics = nustd.kv.PrimitiveListRef.slot()
    classes = nustd.kv.PrimitiveListRef.slot()
    system = nustd.kv.BoolRef.slot()
    icon = nustd.kv.StrRef.slot()
    meta = nustd.kv.DictRef.slot(object)
    prog_version = nustd.kv.IntRef.slot()
    spec = nustd.kv.StrRef.slot()
    created_at = nustd.kv.FloatRef.slot()
    modified_at = nustd.kv.FloatRef.slot()


class Entry(nu.Shape):
    """A node inside a plane: ``Space.entries[container].children[node]``.

    ``name`` is required and unique among the container's live entries
    (``Space.indexes.by_name``); the same name may repeat in other planes.
    Its position is the fractional key the ordered view keeps it under: the
    entries list in their container's order. ``removed_at`` is the soft
    removal stamp, absent while the entry is live. A stamped entry keeps its
    place, so a restore puts it back where it was.
    """

    name = nustd.kv.StrRef.slot()
    removed_at = nustd.kv.FloatRef.slot()


class Children(nu.Shape):
    """One container's entries, in order: ``Space.entries[container]``.

    ``children`` holds every entry ever placed in the container, live and
    stamped, by node id, ordered by fractional position (FractionalIndexed):
    the "by container" index. A cell and a plane are both children.

    A reader of the membership follows each child, not the collection:
    ``children.on_children_change()`` names the child an entry was put for
    or deleted for (an add, a link, a transfer in or out), and
    ``children.on_descendants_change("*", "removed_at")`` the child a
    removal or a restore stamped or cleared. Both deliver the stored path
    of the write; the reader picks the child's id out of it with ``emit=``
    (``k[-1]`` and ``k[-2]``, :func:`nuspace.ops.node.on_children_change`).
    A rename and a move reach neither.

    ``cell_count`` and ``plane_count`` count the live entries of each kind,
    kept by the ops that change them in the same commit, so a count is one
    read. Made with the plane; a space made before them has them from its
    first kernel start (``nuspace.shapes.stores.backfill``), so a reader
    falls back to ``0``.
    """

    children = nustd.kv.OrderedDictRef.slot(Entry)
    cell_count = nustd.kv.IntRef.slot()
    plane_count = nustd.kv.IntRef.slot()
