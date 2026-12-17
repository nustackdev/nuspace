"""The one node op implementation under ``nuspace.cell`` and ``nuspace.plane``.

A plane and a cell are both nodes; their ops are one implementation here,
and the two modules are facades over it: generic ops (any node) under
``nuspace.cell``, container ops under ``nuspace.plane``. A kind-specific
check lives in the op, never in a second op.

One input type per op. An op on an entry (link, move, transfer, rename,
remove, restore, title, exists) takes a :class:`~nuspace.cell.Cell` and
acts on the entry it was reached through; ``Cell.from_id(id)`` is a
node's canonical one (a plane's one, a linked cell's oldest live entry).
An op on the node alone (set_prog, set_meta, set_icon, set_classes, and
the reads and watches of a plane's children) takes a node id term.

Stamps: every stamp belongs to its Shape and means one thing. A write to a
node's own slots stamps that node's ``modified_at``, nothing else; its
``prog_version`` moves with the prog only. A write to a plane's entries
(an add, link, move, transfer, rename, remove, restore) writes those
entries and the plane's live counts, nothing else: a reader follows each
child's entry (:func:`on_children_change`), never a stamp over all of
them. Nothing travels to a parent.

Cost: checks walk the chain to root (O(depth)) and a node's parents
(O(links)); writes touch a constant number of keys. One exception: placing
a plane in its container's child planes index is a few seeks, unless it
lands between two cells, where the container's entries are walked to the
next plane (:func:`_planes_listed`). That is paid per plane placed, never
per cell.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Literal

import nu
import nustd.time
from nu.lang import UNSET, Unset
from nuspace.errors import Exists, Missing, Refused, Removed
from nuspace.shapes.node import PLANE, ROOT, UNTITLED
from nuspace.shapes.space import Space
from nuspace.utils import anchor_of, keys_of, place
from nuspace.utils.checks import (
    a_plane,
    anchored,
    kind_of,
    name_free,
    name_spelled,
    node_known,
    node_live,
    not_root,
    when,
)
from nuspace.utils.fabrics import written
from nuspace.utils.names import NAME_TRIES, generated_name
from nuspace.utils.tree import (
    chain_term,
    entry,
    no_cycle,
    parent_of,
    parents,
    stamped,
    stamped_above,
)
from nustd.functools import reduce


if TYPE_CHECKING:
    from collections.abc import Callable

    from nuspace.cell import Cell
    from nustd.kv import IntRef, OrderedDictRef


__all__ = [
    "DEFAULT_ICON",
    "ICON_PREFIXES",
    "add",
    "child_planes",
    "children",
    "counts",
    "exists",
    "free_name",
    "has_child",
    "link",
    "move",
    "on_children_change",
    "remove",
    "rename",
    "restore",
    "set_classes",
    "set_icon",
    "set_meta",
    "set_prog",
    "title",
    "transfer",
    "with_entry",
]


#: The prefixes an icon is spelled with: a lucide name, an emoji, or a gricon seed after it.
#: A bare lucide name (no prefix) is refused here: writes spell the prefix.
ICON_PREFIXES = ("lucide:", "emoji:", "gricon:")

#: No icon stored: the UI draws the gricon of the node's id.
DEFAULT_ICON = ""


def with_entry(cell: Cell, body: Callable[[nu.Str, nu.Str], nu.Nu]) -> nu.Nu:
    """``body(node, container)``: the entry ``cell`` reaches, its node and plane (``""`` for root).

    One resolve, read once into a frame held for the whole op, so a write
    in the op never moves what it reads.

    Raises:
        Missing: When it runs: nothing at ``cell``.
    """
    return nu.let(
        lambda at: body(nu.Str(nu.List(at)[1]), nu.Str(nu.List(at)[0])),
        at=cell.where,
    )


def _on_node(node: nu.StrArg, body: Callable[[nu.Str], nu.Nu]) -> nu.Nu:
    """``body(node)``: the node id read once into a frame held for the whole op."""
    return nu.let(lambda n: body(nu.Str(n)), n=node)


def _icon_spelled(icon: nu.StrArg) -> nu.Nu:
    """``icon`` is ``""``, or one of :data:`ICON_PREFIXES` with something after it.

    Raises:
        Refused: It is spelled otherwise.
    """
    i = nu.Str(icon)
    head = nu.Str(i.split(":")[0]) + ":"
    known = nu.List.of(*ICON_PREFIXES).contains(head)
    ok = (i == "").or_(known.and_(i.len() > head.len()))
    why = ": spell it lucide:<name>, emoji:<char> or gricon:<seed>, or '' for none"
    return nu.Ensure(ok, "icon ", i, why, exc_cls=Refused)


def _classes_spelled(classes: nu.ListArg) -> nu.Nu:
    """``classes`` is a list of names, each a non-empty str written without the selector's dot.

    Raises:
        TypeError: A bare string, or a class that is not a non-empty str.
    """
    listed = nu.Bool(nu.IsInstance(classes, nu.Literal((list, tuple))))

    def one(c: nu.ObjectRef) -> nu.Nu:
        n = nu.Str(c)
        bad = nu.Bool(nu.IsInstance(c, str)).not_().or_(n == "").or_(n.startswith("."))
        why = ": a name, written without the selector's dot"
        return nu.Reject(bad, "class ", nu.ToStr(c), why, exc_cls=TypeError)

    return nu.Ensure(
        listed,
        "classes is a list of names, eg ['web'], not a bare string",
        exc_cls=TypeError,
    ) >> nu.ForEachDo(classes, one)


def _told(kind: nu.StrArg, what: nu.StrArg) -> nu.Nu:
    """Queue ``<kind>_<what>`` (``plane_removed``, ``cell_restored``) once the term runs."""
    from nuspace._telemetry.usage import TELEMETRY, Track  # importing nuspace reaches no telemetry

    return Track(TELEMETRY, nu.Str(kind) + "_" + what)


def _indexed() -> nu.Bool:
    """Whether the space keeps the child planes index and the live counts: made with it, or filled at a kernel start.

    Root's ``cell_count`` marks it: :func:`~nuspace.shapes.stores.backfill`
    writes it last. Every write to the index and the counts is skipped
    without it, so an older space opened by a script is never half kept:
    the backfill fills them whole. One point read.
    """
    return Space.entries[ROOT].cell_count.exists()


def _counted(container: nu.StrArg, node: nu.StrArg, by: int) -> nu.Nu:
    """``container``'s live count of ``node``'s kind moved by ``by`` (``1`` or ``-1``)."""
    held = Space.entries[container]

    def moved(count: IntRef) -> nu.Nu:
        return count.set(count.fallback(0) + by)

    kept = nu.IfDo(Space.nodes[node].kind == PLANE, moved(held.plane_count), moved(held.cell_count))
    return nu.IfDo(_indexed(), kept)


def _after(listed: OrderedDictRef, at: nu.StrArg) -> nu.Str:
    """The id after ``at`` in ``listed``, ``""`` at the end. One seek."""
    return nu.Str(nu.List(listed.keys(after=at, limit=1)).iter().first(default=""))


def _before(listed: OrderedDictRef, at: nu.StrArg) -> nu.Str:
    """The id before ``at`` in ``listed``, ``""`` at the start. One seek."""
    return nu.Str(nu.List(listed.reversed_keys(before=at, limit=1)).iter().first(default=""))


def _planes_listed(container: nu.StrArg, node: nu.StrArg) -> nu.Nu:
    """Plane ``node``, placed in ``container``'s entries already, put in its child planes index there.

    One rule for an add, a move, a transfer in and a restore: the index
    keeps the entries' order. In turn: no live child plane, or ``node`` last
    among the entries: at the end. A child plane right after it: before
    that one. A child plane right before it, or ``node`` first: after that
    one, or first. Each a seek and a point read.

    Else ``node`` lands between two cells, and the entries are walked past
    it to the next child plane, one index read per entry. Order is the
    container's, kept in fractional keys the index cannot compare; this
    walk is the price until it can.
    """
    ids: OrderedDictRef = Space.indexes.child_planes[container].ids  # type: ignore[assignment]
    listed: OrderedDictRef = Space.entries[container].children  # type: ignore[assignment]

    def put(nxt: nu.ObjectRef, prev: nu.ObjectRef, head: nu.ObjectRef) -> nu.Nu:
        n, p, h = nu.Str(nxt), nu.Str(prev), nu.Str(head)
        walked = nu.Str(
            nu.StepUntil(
                n,
                lambda at: _after(listed, nu.Str(at)),
                lambda at: nu.If(nu.Str(at) == "", True, ids.contains(nu.Str(at))),
            )
        )

        def before(found: nu.ObjectRef) -> nu.Nu:
            f = nu.Str(found)
            return nu.IfDo(f == "", ids.set_item(node, True), ids.insert_before(f, node))

        return nu.IfDo(
            (h == "").or_(n == ""),
            ids.set_item(node, True),
            nu.IfDo(
                ids.contains(n),
                ids.insert_before(n, node),
                nu.IfDo(
                    p == "",
                    ids.insert_before(h, node),
                    nu.IfDo(
                        ids.contains(p),
                        ids.insert_after(p, node),
                        nu.let(before, found=walked),
                    ),
                ),
            ),
        )

    placed = nu.let(
        put,
        nxt=_after(listed, node),
        prev=_before(listed, node),
        head=nu.Str(ids.first(default="")),
    )
    return nu.IfDo(_indexed(), placed)


def _planes_dropped(container: nu.StrArg, node: nu.StrArg) -> nu.Nu:
    """Node ``node`` out of ``container``'s child planes index, when it is there."""
    ids = Space.indexes.child_planes[container].ids
    return nu.IfDo(_indexed(), nu.IfDo(ids.contains(node), ids.del_item(node)))


def _edited(node: nu.StrArg) -> nu.Nu:
    """A write to the node's own slots: its ``modified_at`` stamped, nothing else."""
    return Space.nodes[node].modified_at.set(nustd.time.time())


def _entry_live(container: nu.StrArg, node: nu.StrArg) -> nu.Nu:
    """``node`` has a live entry in ``container``, under a live plane. O(depth).

    Raises:
        Missing: No entry there.
        Removed: The entry is stamped, or a plane above it is.
    """
    listed = Space.entries[container].children
    kind = kind_of(node)
    return (
        nu.Ensure(
            listed.contains(node),
            kind,
            " ",
            node,
            " is not on plane ",
            container,
            exc_cls=Missing,
        )
        >> nu.Reject(stamped(container, node), kind, " ", node, " is removed", exc_cls=Removed)
        >> nu.Reject(
            stamped_above(container) != "", kind, " ", node, " is removed", exc_cls=Removed
        )
    )


def free_name(container: nu.StrArg, wanted: nu.StrArg) -> nu.Str:
    """``wanted`` when it is free in ``container``, else ``""``: no name, so the add names it by its id. One get."""
    names = Space.indexes.by_name[container].ids
    return nu.Str(nu.If(names.get_item(wanted, "") == "", wanted, ""))


def _minted() -> nu.Str:
    """A fresh slug no node holds: drawn again while taken. One point read per try.

    Raises:
        Exists: Every try was taken.
    """
    return nu.Str(
        nu.StepUntil(
            generated_name(),
            lambda n: generated_name(),
            lambda n: Space.nodes.contains(n).not_(),
            limit=NAME_TRIES,
            exc_cls=Exists,
            msg=f"no free id after {NAME_TRIES} tries",
        )
    )


def _placed(
    container: nu.StrArg,
    node: nu.StrArg,
    name: nu.StrArg,
    *,
    before: nu.StrArg | Unset = UNSET,
    after: nu.StrArg | Unset = UNSET,
) -> nu.Nu:
    """A new entry ``(container, node)`` named ``name``, placed, indexed by name and by node."""
    return (
        place(
            Space.entries[container].children,
            node,
            before=before,
            after=after,
            value=nu.Dict.of(name=name),
        )
        >> Space.indexes.by_name[container].ids.set_item(name, node)
        >> parents(node).set_item(container, True)
    )


def add(
    kind: Literal["plane", "cell"],
    container: nu.StrArg,
    prog: nu.StrArg,
    *,
    name: nu.StrArg | Unset = UNSET,
    before: nu.StrArg | Unset = UNSET,
    after: nu.StrArg | Unset = UNSET,
    icon: nu.StrArg = "",
    classes: nu.ListArg[str] = (),
    system: nu.BoolArg = False,
    spec: nu.StrArg = "",
    meta: nu.DictArg[str, Any] | Unset = UNSET,
    fabrics: nu.ListArg[str] | Unset = UNSET,
    id_into: nu.Ref | Unset = UNSET,
    name_into: nu.Ref | Unset = UNSET,
    origin: nu.StrArg = "",
    skip_validation: nu.BoolArg = False,
    _id: nu.StrArg | Unset = UNSET,
) -> nu.Nu:
    """Create a node of ``kind`` in plane ``container``, under a minted id. Hands the id and name back by ref.

    The id is a slug (``quiet-breeze-k3XaPq``) minted here, never changed:
    drawn again while ``Space.nodes`` holds it, a few tries at most. The
    name is ``name``, else the id: a falsy one (``""``) is no name.

    One commit: the node (its prog, the fabrics worked out from it,
    ``prog_version`` 1), for a plane its empty entry list, counts and
    name index, the entry in ``container`` (before or after a sibling, else
    at the end) with its name in ``by_name``, the container in the node's
    ``by_node``, the id appended to ``indexes.planes`` or ``indexes.cells``,
    the id in ``by_spec[spec]`` when given, the container's live count
    plus one. Told to telemetry. Cost: O(depth) for the container check,
    about 25 keys written; a plane also takes its place in the child planes
    index: a few seeks, unless it lands between two cells (then O(the
    entries up to the next plane), :func:`_planes_listed`).

    The prog is built once (:func:`~nuspace.utils.fabrics.written`): its
    fabrics, then compiled and validated, the one check it gets (runs do
    not validate). A prog that does not build or validate is stored all
    the same, with no fabric. ``skip_validation`` (a term) builds it for
    its fabrics only; with ``fabrics`` given as well, nothing builds.

    See :func:`nuspace.plane.add` and :func:`nuspace.cell.add` for the args.
    ``_id`` is the kernel's: a fixed id (``/.init``), never a caller's.

    Raises:
        Exists: No free id after a few tries, or the name is taken in ``container``.
        Missing: No container or anchor with that id.
        Removed: The container or the anchor is removed.
        Refused: The container is a cell, an anchor elsewhere, a name or an
            icon spelled wrong, or the fixed id is root's.
        TypeError: Classes spelled wrong. Both ``before`` and ``after``, at build.
    """
    anchor = anchor_of(before, after)
    created = Space.indexes.planes if kind == PLANE else Space.indexes.cells

    def write(nid: nu.Str, used: nu.ListArg[str], called: nu.Str) -> nu.Nu:
        nodes = Space.nodes
        row = nodes[nid]

        def made(now: nu.ObjectRef) -> nu.Nu:
            fields = (
                row.kind.set(kind)
                >> row.prog.set(prog)
                >> row.fabrics.set(used)
                >> row.classes.set(nu.ToList(classes))
                >> row.system.set(system)
                >> row.icon.set(icon)
                >> row.meta.set(nu.Dict.create() if meta is UNSET else meta)
                >> row.prog_version.set(1)
                >> row.spec.set(spec)
                >> row.created_at.set(now)
                >> row.modified_at.set(now)
            )
            if kind == PLANE:
                fields = (
                    fields
                    >> Space.entries[nid].children.set(nu.Dict.create())
                    >> Space.entries[nid].cell_count.set(0)
                    >> Space.entries[nid].plane_count.set(0)
                    >> Space.indexes.by_name[nid].ids.set(nu.Dict.create())
                    >> nu.IfDo(
                        _indexed(), Space.indexes.child_planes[nid].ids.set(nu.Dict.create())
                    )
                )
            return fields

        writes = (
            _icon_spelled(icon)
            >> _classes_spelled(classes)
            >> name_spelled(called)
            >> nu.Reject(nid == ROOT, kind, " id ", nid, " is root's", exc_cls=Refused)
            >> nu.Reject(nodes.contains(nid), kind, " ", nid, " exists", exc_cls=Exists)
            >> a_plane(container)
            >> anchored(container, anchor, nid)
            >> name_free(container, called)
            >> nu.let(made, now=nustd.time.time())
            >> _placed(container, nid, called, before=before, after=after)
            >> (_planes_listed(container, nid) if kind == PLANE else nu.Noop())
            >> created.set_item(nid, True)
            >> _counted(container, nid, 1)
            >> when(spec, Space.indexes.by_spec[spec].ids.set_item(nid, True))
        )
        if id_into is not UNSET:
            writes = writes >> id_into.set(nid)
        if name_into is not UNSET:
            writes = writes >> name_into.set(called)
        return writes >> told

    from nuspace._telemetry.usage import (
        created as told_created,  # importing nuspace reaches no telemetry
    )

    by = nu.Str(origin)
    told = told_created(
        kind,
        system=(by == "system").or_(system),
        spec=nu.If(by == "spec", "spec", spec),
    )

    def analysed(nid: nu.Str, called: nu.Str) -> nu.Nu:
        scope = {"plane": container, "cell": nid}
        if fabrics is UNSET:
            found = written(prog, scope=scope, skip_validation=skip_validation)
            return nu.let(lambda used: write(nid, used, called), used=found)
        # Fabrics given: skipped, nothing builds; else built to validate, its own fabrics unread.
        checked = nu.let(
            lambda _found: write(nid, fabrics, called), _found=written(prog, scope=scope)
        )
        return nu.IfDo(skip_validation, write(nid, fabrics, called), checked)

    def named(nid: nu.Str) -> nu.Nu:
        if name is UNSET:
            return analysed(nid, nid)
        # Read once: the name lands in several places. A falsy one is no name: the id.
        return nu.let(
            lambda called: analysed(nid, nu.Str(called)),
            called=nu.If(name, name, nid),
        )

    if _id is not UNSET:
        return named(nu.Str(_id))
    return nu.let(lambda nid: named(nu.Str(nid)), nid=_minted())


def link(
    cell: Cell,
    plane: nu.StrArg,
    *,
    name: nu.StrArg | Unset = UNSET,
    before: nu.StrArg | Unset = UNSET,
    after: nu.StrArg | Unset = UNSET,
) -> nu.Nu:
    """Put a cell in one more plane: a new entry, a hard link. Leaf only: a plane has one parent.

    One commit: the entry in ``plane`` (named ``name``, else the name the
    cell was reached by), indexed by name and by node, ``plane``'s live
    cell count plus one. The cell's node, prog and
    state are the same in both. Cost: O(depth), about 6 keys written.

    Raises:
        Missing: No cell, plane or anchor with that id.
        Removed: The cell, the plane or the anchor is removed.
        Exists: The cell is in that plane already (live or removed), or the
            name is taken there.
        Refused: The node is a plane, the target is a cell, a bad anchor or name.
        TypeError: Both ``before`` and ``after``, at build.
    """
    anchor = anchor_of(before, after)

    def body(node: nu.Str, container: nu.Str) -> nu.Nu:
        current = entry(container, node).name
        called = current if name is UNSET else name
        checks = (
            node_live(node)
            >> nu.Reject(
                Space.nodes[node].kind == PLANE,
                "plane ",
                node,
                " cannot be linked: only a cell sits in several planes",
                exc_cls=Refused,
            )
            >> a_plane(plane)
            >> nu.Reject(
                Space.entries[plane].children.contains(node),
                "cell ",
                node,
                " is on plane ",
                plane,
                " already",
                exc_cls=Exists,
            )
            >> anchored(plane, anchor, node)
        )

        def linked(n: nu.ObjectRef) -> nu.Nu:
            nm = nu.Str(n)
            return (
                name_spelled(nm)
                >> name_free(plane, nm)
                >> _placed(plane, node, nm, before=before, after=after)
                >> _counted(plane, node, 1)
            )

        return checks >> nu.let(linked, n=called)

    return with_entry(cell, body)


def move(
    cell: Cell,
    *,
    before: nu.StrArg | Unset = UNSET,
    after: nu.StrArg | Unset = UNSET,
) -> nu.Nu:
    """Reorder a cell among its plane's entries: before or after a sibling, or to the end.

    Writes the plane's entry order (the fractional position); the node is
    not written. A system node may be reordered. Another plane is
    :func:`transfer`. Cost: O(depth), about 5 keys written;
    a plane moved also takes its place in the child planes index: a few
    seeks, unless it lands between two cells (then O(the entries up to the
    next plane), :func:`_planes_listed`).

    Raises:
        Missing: No cell or anchor with that id.
        Removed: The cell's entry or the anchor's is removed.
        Refused: Root, an anchor not in the plane, or the cell itself.
        TypeError: Both ``before`` and ``after``, at build.
    """
    anchor = anchor_of(before, after)

    def body(node: nu.Str, container: nu.Str) -> nu.Nu:
        listed = Space.entries[container].children
        if before is not UNSET:
            moved = listed.move(node, before=before)
        elif after is not UNSET:
            moved = listed.move(node, after=after)
        else:
            last = nu.Str(listed.last())
            moved = nu.IfDo(last != node, listed.move(node, after=last))
        return (
            not_root(node, "moved")
            >> node_known(node)
            >> _entry_live(container, node)
            >> anchored(container, anchor, node)
            >> _planes_dropped(container, node)
            >> moved
            >> nu.IfDo(Space.nodes[node].kind == PLANE, _planes_listed(container, node))
        )

    return with_entry(cell, body)


def _system_checks(node: nu.StrArg, old: nu.StrArg, to: nu.StrArg) -> nu.Nu:
    """The system checks of a transfer, per kind, as they stood for planes and cells.

    A plane: itself not system, the target not system unless root. A cell:
    neither its plane nor the target system (root included).
    """
    nodes = Space.nodes
    system = nodes[node].system.fallback(False)
    target = nodes[to].system.fallback(False)
    source = nodes[old].system.fallback(False)
    a_plane_moves = nu.Reject(
        system, "plane ", node, " is a system plane", exc_cls=Refused
    ) >> nu.Reject(
        (nu.Str(to) != ROOT).and_(target), "plane ", to, " is a system plane", exc_cls=Refused
    )
    a_cell_moves = nu.Reject(
        source, "plane ", old, " is a system plane", exc_cls=Refused
    ) >> nu.Reject(target, "plane ", to, " is a system plane", exc_cls=Refused)
    return nu.IfDo(nodes[node].kind == PLANE, a_plane_moves, a_cell_moves)


def transfer(
    cell: Cell,
    to: nu.StrArg,
    *,
    name: nu.StrArg | Unset = UNSET,
    before: nu.StrArg | Unset = UNSET,
    after: nu.StrArg | Unset = UNSET,
) -> nu.Nu:
    """Transfer a cell, or a plane, to another plane: before or after a child there, or at the end.

    One commit: the entry it was reached through leaves its plane (its
    name freed there) and a new one lands in ``to`` under ``name``, else
    its current name; both planes' live counts moved, the node not
    written. A plane takes everything below it
    along; a linked cell moves only the entry it was reached through. Its
    prog, ``prog_version``, spec and state stay. Runs whose chain changed
    are the dispatcher's to restart. Cost: O(depth) for the checks (the
    cycle check climbs from ``to``), about 12 keys written;
    a plane transferred also takes its place in the child planes index there: a few
    seeks, unless it lands between two cells (then O(the entries up to the
    next plane), :func:`_planes_listed`).

    Raises:
        Missing: No cell, target or anchor with that id.
        Removed: The cell's entry, the target or the anchor is removed.
        Exists: The name is taken in ``to``, or the cell is there already.
        Refused: Root, the same plane (that is :func:`move`), a system
            node or plane (a plane: itself, a system target other than
            root; a cell: a system plane on either side), a cycle, an
            anchor not in ``to``, the target is a cell.
        TypeError: Both ``before`` and ``after``, at build.
    """
    anchor = anchor_of(before, after)

    def body(node: nu.Str, old: nu.Str) -> nu.Nu:
        kind = kind_of(node)
        checks = (
            not_root(node, "transferred")
            >> node_known(node)
            >> _entry_live(old, node)
            >> a_plane(to)
            >> nu.Reject(
                nu.Str(to) == old, kind, " ", node, " is on plane ", to, " already", exc_cls=Refused
            )
            >> _system_checks(node, old, to)
            >> nu.IfDo(Space.nodes[node].kind == PLANE, no_cycle(node, to))
            >> nu.Reject(
                Space.entries[to].children.contains(node),
                kind,
                " ",
                node,
                " is on plane ",
                to,
                " already",
                exc_cls=Exists,
            )
            >> anchored(to, anchor, node)
        )

        def moved(current: nu.ObjectRef, called: nu.ObjectRef) -> nu.Nu:
            nm = nu.Str(called)
            return (
                name_spelled(nm)
                >> name_free(to, nm)
                >> Space.entries[old].children.del_item(node)
                >> Space.indexes.by_name[old].ids.del_item(current)
                >> parents(node).del_item(old)
                >> _planes_dropped(old, node)
                >> _counted(old, node, -1)
                >> _placed(to, node, nm, before=before, after=after)
                >> nu.IfDo(Space.nodes[node].kind == PLANE, _planes_listed(to, node))
                >> _counted(to, node, 1)
            )

        held = entry(old, node).name
        return checks >> nu.let(moved, current=held, called=held if name is UNSET else name)

    return with_entry(cell, body)


def rename(cell: Cell, name: nu.StrArg) -> nu.Nu:
    """Rename the entry a cell was reached through. The node is the same; its id and prog stay.

    One commit: the name on the entry, moved in ``by_name``. The name is
    the entry's: the node is not written. Cost: O(depth), about 3 keys
    written.

    Raises:
        Missing: No cell with that id.
        Removed: It is removed.
        Exists: Another live entry of the plane holds the name.
        Refused: Root, which has no name, or a name spelled wrong.
    """

    def body(node: nu.Str, container: nu.Str) -> nu.Nu:
        names = Space.indexes.by_name[container].ids
        at = entry(container, node)

        def renamed(current: nu.ObjectRef) -> nu.Nu:
            return names.del_item(current) >> names.set_item(name, node) >> at.name.set(name)

        return (
            not_root(node, "renamed")
            >> name_spelled(name)
            >> node_known(node)
            >> _entry_live(container, node)
            >> name_free(container, name, owner=node)
            >> nu.let(renamed, current=at.name)
        )

    return with_entry(cell, body)


def remove(cell: Cell) -> nu.Nu:
    """Remove a cell softly, like ``rm``: the entry it was reached through is stamped.

    One commit: ``removed_at`` on the entry, its name freed in the plane,
    the removal logged in ``Space.removed`` (``<container>/<node>``), the
    plane's live count minus one, a plane out of its child planes index
    (the entry keeps its place). A plane takes
    everything below it along: nothing below is written, its chain passes
    the stamp. A linked cell leaves only that plane; it is gone once every
    entry of it is stamped. The node, its runs, its state and its Entities
    stay, readable. The dispatcher stops runs whose chain passes the stamp. Told
    to telemetry. Cost: O(depth), about 6 keys written.

    Raises:
        Missing: No cell with that id.
        Removed: Its entry is stamped already, or a plane above it is.
        Refused: Root, or a system node.
    """

    def body(node: nu.Str, container: nu.Str) -> nu.Nu:
        at = entry(container, node)
        kind = kind_of(node)

        def stamp(now: nu.ObjectRef) -> nu.Nu:
            return (
                at.removed_at.set(now)
                >> Space.indexes.by_name[container].ids.del_item(at.name)
                >> Space.removed.set_item(
                    nu.Str(container) + "/" + nu.Str(node),
                    nu.Dict.of(container=container, node=node),
                )
                >> _planes_dropped(container, node)
                >> _counted(container, node, -1)
                >> _told(kind, "removed")
            )

        return (
            not_root(node, "removed")
            >> node_known(node)
            >> _entry_live(container, node)
            >> nu.Reject(
                Space.nodes[node].system.fallback(False),
                kind,
                " ",
                node,
                " is a system ",
                kind,
                exc_cls=Refused,
            )
            >> nu.let(stamp, now=nustd.time.time())
        )

    return with_entry(cell, body)


def restore(cell: Cell) -> nu.Nu:
    """Bring back a cell removed by itself: the stamp cleared, back where it was.

    Takes back what :func:`remove` wrote: the stamp erased, the name back
    in the plane's index, the log entry dropped, the live count plus one.
    The entry keeps its position, and a plane takes its place in the child
    planes index again. A plane brings back everything below it (nothing
    below was stamped by its removal); what was removed below it on its own
    stays removed. The node is not written, its ``prog_version`` stays. Its plane's live run sees it back
    in its membership and starts it again. Told to telemetry. Cost:
    O(depth), about 6 keys written; a plane restored also takes its place in
    the child planes index: a few seeks, unless it lands between two cells
    (then O(the entries up to the next plane), :func:`_planes_listed`).

    Raises:
        Missing: No cell with that id, or no entry of it there.
        Refused: It is not removed, or it went with a plane removed above
            it (restore that one).
        Removed: The plane it sits in is removed.
        Exists: Another live entry of the plane took its name since.
    """

    def body(node: nu.Str, container: nu.Str) -> nu.Nu:
        at = entry(container, node)
        kind = kind_of(node)
        listed = Space.entries[container].children
        above = stamped_above(container)
        unstamped = stamped(container, node).not_()
        checks = (
            not_root(node, "restored")
            >> node_known(node)
            >> nu.Ensure(
                listed.contains(node),
                kind,
                " ",
                node,
                " is not on plane ",
                container,
                exc_cls=Missing,
            )
            >> nu.Reject(
                unstamped.and_(above != ""),
                kind,
                " ",
                node,
                " went with ",
                above,
                ": restore that one",
                exc_cls=Refused,
            )
            >> nu.Reject(unstamped, kind, " ", node, " is not removed", exc_cls=Refused)
            >> nu.Reject(above != "", "plane ", container, " is removed", exc_cls=Removed)
            >> name_free(container, at.name)
        )
        writes = (
            at.removed_at.erase()
            >> Space.indexes.by_name[container].ids.set_item(at.name, node)
            >> Space.removed.del_item(nu.Str(container) + "/" + nu.Str(node))
            >> nu.IfDo(Space.nodes[node].kind == PLANE, _planes_listed(container, node))
            >> _counted(container, node, 1)
            >> _told(kind, "restored")
        )
        return checks >> writes

    return with_entry(cell, body)


def set_prog(
    cell: nu.StrArg,
    prog: nu.StrArg,
    *,
    fabrics: nu.ListArg[str] | Unset = UNSET,
    skip_validation: nu.BoolArg = False,
) -> nu.Nu:
    """Replace a node's prog, a plane's or a cell's. Live runs keep the old one.

    One commit: prog, fabrics (worked out from the prog, which builds it in
    this process), ``prog_version`` +1, the node's ``modified_at``; no
    parent is written. Cost: O(depth), about 4 keys written.

    The prog is built once (:func:`~nuspace.utils.fabrics.written`): its
    fabrics, then compiled and validated, the one check it gets (runs do
    not validate). Validation never fails the write: a prog that does not
    build or validate stores fine and uses no fabric. ``skip_validation``
    (a term) builds it for its fabrics only; with ``fabrics`` given as
    well, nothing builds.

    Worked out here, the build runs inside the caller's commit. A caller
    that brackets it works the fabrics out first, in its own step outside
    the bracket (``written``), and passes ``fabrics=`` and
    ``skip_validation=True``.

    Raises:
        Missing: No node with that id.
        Removed: It is removed.
    """

    def body(node: nu.Str) -> nu.Nu:
        row = Space.nodes[node]

        def stored(used: nu.ListArg[str]) -> nu.Nu:
            return (
                row.prog.set(prog)
                >> row.fabrics.set(used)
                >> row.prog_version.set(row.prog_version.fallback(0) + 1)
                >> _edited(node)
            )

        live = node_live(node)
        scope = {"plane": parent_of(node), "cell": node}
        if fabrics is UNSET:
            found = written(prog, scope=scope, skip_validation=skip_validation)
            return live >> nu.let(stored, used=found)
        # Fabrics given: skipped, nothing builds; else built to validate, its own fabrics unread.
        checked = nu.let(lambda _found: stored(fabrics), _found=written(prog, scope=scope))
        return live >> nu.IfDo(skip_validation, stored(fabrics), checked)

    return _on_node(cell, body)


def set_meta(cell: nu.StrArg, fields: nu.DictArg[str, Any]) -> nu.Nu:
    """Merge ``fields`` into a node's free meta dict, shallow. Cost: O(fields + depth).

    Raises:
        Missing: No node with that id.
        Removed: It is removed.
    """

    def body(node: nu.Str) -> nu.Nu:
        return node_live(node) >> Space.nodes[node].meta.update(fields) >> _edited(node)

    return _on_node(cell, body)


def set_icon(cell: nu.StrArg, icon: nu.StrArg) -> nu.Nu:
    """Set a node's icon: ``lucide:<name>``, ``emoji:<char>``, ``gricon:<seed>`` or ``""``. Cost: O(depth).

    Raises:
        Missing: No node with that id.
        Removed: It is removed.
        Refused: An icon spelled otherwise.
    """

    def body(node: nu.Str) -> nu.Nu:
        return (
            node_live(node)
            >> _icon_spelled(icon)
            >> Space.nodes[node].icon.set(icon)
            >> _edited(node)
        )

    return _on_node(cell, body)


def set_classes(cell: nu.StrArg, classes: nu.ListArg[str]) -> nu.Nu:
    """Set a node's classes, the tags selectors match on: names, eg ``["web"]``. Cost: O(depth).

    Raises:
        Missing: No node with that id.
        Removed: It is removed.
        TypeError: Classes spelled wrong.
    """

    def body(node: nu.Str) -> nu.Nu:
        return (
            node_live(node)
            >> _classes_spelled(classes)
            >> Space.nodes[node].classes.set(nu.ToList(classes))
            >> _edited(node)
        )

    return _on_node(cell, body)


def _chain_live(chain: nu.ListArg) -> nu.Bool:
    """Whether no entry along ``chain`` is stamped and each is there. One read per level."""
    ids = nu.List(chain)
    ok = reduce(
        lambda good, pair: (
            nu.Bool(good)
            .and_(nu.Bool(Space.entries[nu.Tuple(pair)[0]].children.contains(nu.Tuple(pair)[1])))
            .and_(nu.Bool(stamped(nu.Tuple(pair)[0], nu.Tuple(pair)[1])).not_())
        ),
        nu.Zip(ids[:-1], ids[1:]),
        True,
    )
    return nu.Bool(ok)


def exists(cell: Cell, *, removed: nu.BoolArg = False) -> nu.Bool:
    """Whether the cell is in the space: every entry along the chain to the entry it reaches is live.

    A read, never raises: a path that finds nothing is False. ``@id`` asks
    about its canonical entry (a linked cell's oldest live one).
    ``removed=True`` counts a removed node as well: only its node is asked
    for. Cost: O(depth).
    """
    # A path that finds nothing is not there: resolving it raises Missing.
    found = Space.nodes.contains(cell.id).and_(nu.Bool(removed).or_(_chain_live(chain_term(cell))))
    return nu.Bool(nu.TryCatch(found, errors=(Missing,), catch=lambda _: nu.Literal(False)))


def title(cell: Cell) -> nu.Str:
    """What a list or a header shows for a cell: its name, ``Untitled`` for root. Cost: O(links).

    A removed cell keeps its name.

    Raises:
        Missing: No node with that id.
    """

    def body(node: nu.Str, container: nu.Str) -> nu.Nu:
        shown = nu.If(nu.Str(node) == ROOT, UNTITLED, entry(container, node).name.fallback(""))
        return nu.Str(
            nu.Require(
                Space.nodes.contains(node), shown, nu.Str("no cell ") + node, exc_cls=Missing
            )
        )

    return nu.Str(with_entry(cell, body))


def has_child(plane: nu.StrArg, node: nu.StrArg) -> nu.Bool:
    """Whether ``node`` is a live child of ``plane``: an entry there, not stamped. A read, two point reads.

    What a follower of one child re-reads on each wake
    (:func:`nuspace.utils.watch.follow_children`): the notice says which
    child, this says what holds now. Asks nothing above the plane.
    """
    held = Space.entries[plane].children.contains(node)
    return nu.Bool(nu.If(held, stamped(plane, node).not_(), False))


def children(
    plane: nu.StrArg,
    *,
    exclude_planes: nu.BoolArg = False,
    after: nu.StrArg | Unset = UNSET,
    before: nu.StrArg | Unset = UNSET,
    limit: nu.IntArg | Unset = UNSET,
) -> nu.List:
    """A plane's live children, cells and planes, in order. A read: ``[]`` for a plane with none.

    ``exclude_planes=True`` keeps only its cells: a plane's prog composes
    those, its child planes run when something opens or boots them.

    A window: the first ``limit`` live children from the start, or past
    ``after``, or the ``limit`` before ``before`` (still in plane order).
    Removed entries keep their place, so the window reads on past them until
    it holds ``limit`` or the plane ends: a shorter one means there are no
    more. The last id of a window is the ``after`` of the next one (the first,
    the ``before`` of the one above). ``after`` and ``before`` are ids the
    plane holds, read in the same commit; an absent one raises KeyError.

    Cost: one point read per entry read for its stamp, one more per live
    entry with ``exclude_planes``. A window reads its keys ``limit`` at a
    time: O(limit + the removed entries it passes). No ``limit``: every
    entry.
    """
    listed = Space.entries[plane].children

    def live(p: nu.ObjectRef, kept_up: nu.ObjectRef) -> nu.Nu:
        pid = nu.Str(p)
        index = Space.indexes.child_planes[pid].ids

        def kept(n: nu.ObjectRef) -> nu.Bool:
            kid = nu.Str(n)
            alive = stamped(pid, kid).not_()
            a_cell = nu.If(kept_up, index.contains(kid).not_(), Space.nodes[kid].kind != PLANE)
            return alive.and_(nu.If(exclude_planes, a_cell, True))

        def held(keys: nu.Nu) -> nu.List:
            return nu.list(keys).iter().filter(kept).to_list()

        if limit is UNSET:
            if before is not UNSET:
                return held(nu.List(listed.reversed_keys(before=before)).reversed().to_list())
            return held(listed.keys() if after is UNSET else listed.keys(after=after))
        return _window(listed, held, after=after, before=before, limit=limit)

    return nu.List(nu.let(live, p=plane, kept_up=_indexed()))


def _window(
    listed: nu.Nu,
    held: Callable[[nu.Nu], nu.List],
    *,
    after: nu.StrArg | Unset,
    before: nu.StrArg | Unset,
    limit: nu.IntArg,
) -> nu.List:
    """Up to ``limit`` ids ``held`` keeps, read ``limit`` keys at a time past ``after`` or before ``before``.

    Each page adds what ``held`` keeps of it, up to ``limit`` in all; the
    read stops once that many are in or a page comes back short (the
    plane's end). Backwards, pages are read nearest first and the ids put
    back in plane order at the end.
    """
    back = before is not UNSET

    def page(at: nu.StrArg | Unset) -> nu.List:
        if back:
            return nu.List(listed.reversed_keys(before=at, limit=limit))
        return nu.List(
            listed.keys(limit=limit) if at is UNSET else listed.keys(after=at, limit=limit)
        )

    def grow(ids: nu.Nu, keys: nu.ObjectRef) -> nu.Dict:
        got, read = nu.List(ids), nu.List(keys)
        room = nu.Sub(limit, got.len())
        return nu.Dict.of(
            ids=got + held(read)[:room],
            at=nu.If(read.len() == 0, "", read[-1]),
            end=read.len() < limit,
        )

    def more(state: nu.ObjectRef) -> nu.Dict:
        st = nu.Dict(state)
        return nu.Dict(nu.let(lambda keys: grow(st["ids"], keys), keys=page(nu.Str(st["at"]))))

    def done(state: nu.ObjectRef) -> nu.Bool:
        st = nu.Dict(state)
        return nu.Bool(st["end"]).or_(nu.List(st["ids"]).len() >= limit)

    first = nu.let(lambda keys: grow(nu.List.create(), keys), keys=page(before if back else after))
    ids = nu.List(nu.Dict(nu.StepUntil(first, more, done))["ids"])
    return ids.reversed().to_list() if back else ids


def child_planes(plane: nu.StrArg, *, limit: nu.IntArg | Unset = UNSET) -> nu.List:
    """A plane's live child planes, in order. A read: ``[]`` for a plane with none.

    Read off the child planes index, which holds live planes only: the
    first ``limit`` of them, else all. Cost: one read of the keys. In a
    space not kept yet (made before the index, no kernel started since),
    the plane's entries are walked: O(its entries).
    """
    ids = Space.indexes.child_planes[plane].ids
    held = keys_of(ids) if limit is UNSET else nu.List(ids.keys(limit=limit))
    walked = (
        children(plane, limit=limit).iter().filter(lambda n: Space.nodes[nu.Str(n)].kind == PLANE)
    )
    return nu.List(nu.If(_indexed(), held, walked.to_list()))


def counts(plane: nu.StrArg) -> nu.Dict:
    """How many live children a plane holds: ``{cells, planes}``. A read: two point reads.

    Kept by the ops (``Children.cell_count``, ``.plane_count``). In a space
    not kept yet (made before the counts, no kernel started since), the
    plane's entries are walked: O(its entries), as :func:`child_planes`.
    """
    held = Space.entries[plane]
    kept = nu.Dict.of(cells=held.cell_count.fallback(0), planes=held.plane_count.fallback(0))

    def walked(every: nu.ObjectRef, cells: nu.ObjectRef) -> nu.Dict:
        n, c = nu.List(every).len(), nu.List(cells).len()
        return nu.Dict.of(cells=c, planes=nu.Sub(n, c))

    walk = nu.let(walked, every=children(plane), cells=children(plane, exclude_planes=True))
    return nu.Dict(nu.If(_indexed(), kept, walk))


def on_children_change(plane: nu.StrArg) -> nu.Nu:
    """A watch over a plane's membership, one notice per child: its id.

    Fires for a child added, linked, transferred in or out (its entry put
    or deleted), removed or restored (its ``removed_at`` stamped or
    cleared). A rename, a move and a child's own slots wake nothing. A
    notice says which child to look at, never what happened: the reader
    re-reads (:func:`has_child`). Two kv subscriptions, each delivering
    the stored path of the write: ``emit`` picks the child's id out of it.
    Never raises.
    """
    listed = Space.entries[plane].children
    return nu.OnAny(
        listed.on_children_change(emit=lambda k: k[-1]),
        listed.on_descendants_change("*", "removed_at", emit=lambda k: k[-2]),
    )
