"""The one node op implementation under ``nuspace.cell`` and ``nuspace.plane``.

A plane and a cell are both nodes; their ops are one implementation here,
and the two modules are facades over it: generic ops (any node) under
``nuspace.cell``, container ops under ``nuspace.plane``. A kind-specific
check lives in the op, never in a second op.

What an op acts on is a cell: a :class:`~nuspace.cell.CellRef` (the entry it
was reached through) or a node id (its canonical chain: a plane's one, a
linked cell's oldest live entry). An op on an entry (move, transfer,
rename, remove, restore) acts on the entry the cell was reached through.

Versions: a write to an entry bumps its container's ``version`` and stamps
its ``modified_at``; a write to a node stamps its ``modified_at`` and bumps
the ``version`` of every plane holding it. ``prog_version`` moves with the
prog only.

Cost: no op depends on the space's size. Checks walk the chain to root
(O(depth)) and a node's parents (O(links)); writes touch a constant number
of keys.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Literal

import nu
import nu.meta
import nustd.time
from nu.lang import UNSET, Unset
from nuspace.cell import CellRef
from nuspace.errors import Exists, Missing, Refused, Removed
from nuspace.ops.run import chain_term
from nuspace.shapes.node import CELL, PLANE, ROOT, UNTITLED
from nuspace.shapes.space import Space
from nuspace.utils import Iterate, Require, anchor_of, keys_of, place
from nuspace.utils.checks import (
    a_plane,
    anchored,
    kind_of,
    name_free,
    name_spelled,
    node_known,
    node_live,
    not_root,
    refuse,
    text,
    when,
)
from nuspace.utils.fabrics import GetFabricsList
from nuspace.utils.names import NAME_TRIES, generated_name
from nuspace.utils.tree import alive, entry, no_cycle, parent_of, parents, stamped, stamped_above
from nustd.functools import reduce


if TYPE_CHECKING:
    from collections.abc import Callable

    from nustd.kv import LogDictRef


__all__ = [
    "DEFAULT_ICON",
    "ICON_PREFIXES",
    "CellArg",
    "add",
    "children",
    "exists",
    "free_name",
    "link",
    "move",
    "on",
    "on_change",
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
]


#: What an op takes for the cell it acts on: a handle, or a node id.
CellArg = CellRef | str | nu.Nu

#: The prefixes an icon is spelled with: a lucide name, an emoji, or a gricon seed after it.
#: A bare lucide name (no prefix) is refused here: writes spell the prefix.
ICON_PREFIXES = ("lucide:", "emoji:", "gricon:")

#: No icon stored: the UI draws the gricon of the node's id.
DEFAULT_ICON = ""


def on(cell: CellArg, body: Callable[[nu.Str, nu.Str], nu.Nu]) -> nu.Nu:
    """``body(node, container)``: the node acted on and the plane it was reached through, read once.

    A :class:`CellRef` gives the entry it reaches; an id its canonical parent
    (``""`` for root). Both are read once into a frame held for the whole
    op, so a write in the op never moves what it reads.
    """
    if isinstance(cell, CellRef):
        node, container = cell.id, cell.container
    else:
        node, container = cell, parent_of(cell)
    return nu.let(
        lambda node, container: body(nu.Str(node), nu.Str(container)),
        node=node,
        container=container,
    )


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
    return refuse(ok.not_(), Refused, "icon ", i, why)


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
        return refuse(bad, TypeError, "class ", nu.ToStr(c), why)

    return refuse(
        listed.not_(), TypeError, "classes is a list of names, eg ['web'], not a bare string"
    ) >> nu.ForEachDo(classes, one)


def _told(kind: nu.StrArg, what: str) -> nu.Nu:
    """Queue ``<kind>_<what>`` (``plane_removed``, ``cell_restored``) once the term runs."""
    from nuspace._telemetry.usage import TELEMETRY, Track  # importing nuspace reaches no telemetry

    return Track(TELEMETRY, nu.Str(kind) + f"_{what}")


def _bump(container: nu.StrArg) -> nu.Nu:
    """Count a write under a plane on its ``version``."""
    version = Space.nodes[container].version
    return version.set(version.fallback(0) + 1)


def _touched(container: nu.StrArg) -> nu.Nu:
    """A change to a plane's entries: its ``modified_at`` stamped, its ``version`` +1."""
    return Space.nodes[container].modified_at.set(nustd.time.time()) >> _bump(container)


def _edited(node: nu.StrArg) -> nu.Nu:
    """A write to the node itself: its ``modified_at`` stamped, every parent's ``version`` +1."""
    held = keys_of(parents(node))
    return Space.nodes[node].modified_at.set(nustd.time.time()) >> nu.ForEachDo(
        held, lambda c: _bump(nu.Str(c))
    )


def _entry_live(container: nu.StrArg, node: nu.StrArg) -> nu.Nu:
    """``node`` has a live entry in ``container``, under a live plane. O(depth).

    Raises:
        Missing: No entry there.
        Removed: The entry is stamped, or a plane above it is.
    """
    listed = Space.entries[container].children
    kind = kind_of(node)
    return (
        refuse(
            listed.contains(node).not_(), Missing, kind, " ", node, " is not on plane ", container
        )
        >> refuse(stamped(container, node), Removed, kind, " ", node, " is removed")
        >> refuse(stamped_above(container) != "", Removed, kind, " ", node, " is removed")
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
        Iterate(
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
    origin: Literal["", "spec", "system"] = "",
    _id: nu.StrArg | Unset = UNSET,
) -> nu.Nu:
    """Create a node of ``kind`` in plane ``container``, under a minted id. Hands the id and name back by ref.

    The id is a slug (``quiet-breeze-k3XaPq``) minted here, never changed:
    drawn again while ``Space.nodes`` holds it, a few tries at most. The
    name is ``name``, else the id: a falsy one (``""``) is no name.

    One commit: the node (its prog, the fabrics worked out from it,
    ``prog_version`` 1, ``version`` 0), for a plane its empty entry list and
    name index, the entry in ``container`` (before or after a sibling, else
    at the end) with its name in ``by_name``, the container in the node's
    ``by_node``, the id appended to ``indexes.planes`` or ``indexes.cells``,
    the id in ``by_spec[spec]`` when given, the container's ``modified_at``
    stamped and ``version`` +1. Told to telemetry. Cost: O(depth) for the
    container check, about 25 keys written.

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
                >> row.version.set(0)
                >> row.spec.set(spec)
                >> row.created_at.set(now)
                >> row.modified_at.set(now)
            )
            if kind == PLANE:
                fields = (
                    fields
                    >> Space.entries[nid].children.set(nu.Dict.create())
                    >> Space.indexes.by_name[nid].ids.set(nu.Dict.create())
                )
            return fields

        writes = (
            _icon_spelled(icon)
            >> _classes_spelled(classes)
            >> name_spelled(called)
            >> refuse(nid == ROOT, Refused, kind, " id ", nid, " is root's")
            >> refuse(nodes.contains(nid), Exists, kind, " ", nid, " exists")
            >> a_plane(container)
            >> anchored(container, anchor, nid)
            >> name_free(container, called)
            >> nu.let(made, now=nustd.time.time())
            >> _placed(container, nid, called, before=before, after=after)
            >> created.set_item(nid, True)
            >> _touched(container)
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

    told = told_created(
        kind,
        system=True if origin == "system" else system,
        spec="spec" if origin == "spec" else spec,
    )

    def analysed(nid: nu.Str, called: nu.Str) -> nu.Nu:
        if fabrics is not UNSET:
            return write(nid, fabrics, called)
        return nu.let(
            lambda found: write(nid, found, called),
            found=nu.TryCatch(
                GetFabricsList(nu.MSource(prog).construct(scope={"plane": container, "cell": nid})),
                errors=nu.meta.ConstructionError,
                catch=nu.Literal([]),
            ),
        )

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
    cell: CellArg,
    plane: nu.StrArg,
    *,
    name: nu.StrArg | Unset = UNSET,
    before: nu.StrArg | Unset = UNSET,
    after: nu.StrArg | Unset = UNSET,
) -> nu.Nu:
    """Put a cell in one more plane: a new entry, a hard link. Leaf only: a plane has one parent.

    One commit: the entry in ``plane`` (named ``name``, else the name the
    cell was reached by), indexed by name and by node, ``plane``'s
    ``modified_at`` stamped and ``version`` +1. The cell's node, prog and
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
            >> refuse(
                Space.nodes[node].kind == PLANE,
                Refused,
                "plane ",
                node,
                " cannot be linked: only a cell sits in several planes",
            )
            >> a_plane(plane)
            >> refuse(
                Space.entries[plane].children.contains(node),
                Exists,
                "cell ",
                node,
                " is on plane ",
                plane,
                " already",
            )
            >> anchored(plane, anchor, node)
        )

        def linked(n: nu.ObjectRef) -> nu.Nu:
            nm = nu.Str(n)
            return (
                name_spelled(nm)
                >> name_free(plane, nm)
                >> _placed(plane, node, nm, before=before, after=after)
                >> _touched(plane)
            )

        return checks >> nu.let(linked, n=called)

    return on(cell, body)


def move(
    cell: CellArg,
    *,
    before: nu.StrArg | Unset = UNSET,
    after: nu.StrArg | Unset = UNSET,
) -> nu.Nu:
    """Reorder a cell among its plane's entries: before or after a sibling, or to the end.

    Writes the plane's entry order (the fractional position) and stamps the
    plane's ``modified_at``, ``version`` +1; the node is not written. A
    system node may be reordered. Another plane is :func:`transfer`. Cost:
    O(depth), about 5 keys written.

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
            >> moved
            >> _touched(container)
        )

    return on(cell, body)


def _system_checks(node: nu.StrArg, old: nu.StrArg, to: nu.StrArg) -> nu.Nu:
    """The system checks of a transfer, per kind, as they stood for planes and cells.

    A plane: itself not system, the target not system unless root. A cell:
    neither its plane nor the target system (root included).
    """
    nodes = Space.nodes
    system = nodes[node].system.fallback(False)
    target = nodes[to].system.fallback(False)
    source = nodes[old].system.fallback(False)
    a_plane_moves = refuse(system, Refused, "plane ", node, " is a system plane") >> refuse(
        (nu.Str(to) != ROOT).and_(target), Refused, "plane ", to, " is a system plane"
    )
    a_cell_moves = refuse(source, Refused, "plane ", old, " is a system plane") >> refuse(
        target, Refused, "plane ", to, " is a system plane"
    )
    return nu.IfDo(nodes[node].kind == PLANE, a_plane_moves, a_cell_moves)


def transfer(
    cell: CellArg,
    to: nu.StrArg,
    *,
    name: nu.StrArg | Unset = UNSET,
    before: nu.StrArg | Unset = UNSET,
    after: nu.StrArg | Unset = UNSET,
) -> nu.Nu:
    """Transfer a cell, or a plane, to another plane: before or after a child there, or at the end.

    One commit: the entry it was reached through leaves its plane (its
    name freed there) and a new one lands in ``to`` under ``name``, else
    its current name; ``modified_at`` stamped on the node and on both
    planes, ``version`` +1 on both. A plane takes everything below it
    along; a linked cell moves only the entry it was reached through. Its
    prog, ``prog_version``, spec and state stay. Runs whose chain changed
    are the dispatcher's to restart. Cost: O(depth) for the checks (the
    cycle check climbs from ``to``), about 12 keys written.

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
            >> refuse(nu.Str(to) == old, Refused, kind, " ", node, " is on plane ", to, " already")
            >> _system_checks(node, old, to)
            >> nu.IfDo(Space.nodes[node].kind == PLANE, no_cycle(node, to))
            >> refuse(
                Space.entries[to].children.contains(node),
                Exists,
                kind,
                " ",
                node,
                " is on plane ",
                to,
                " already",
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
                >> _touched(old)
                >> _placed(to, node, nm, before=before, after=after)
                >> _touched(to)
                >> Space.nodes[node].modified_at.set(nustd.time.time())
            )

        held = entry(old, node).name
        return checks >> nu.let(moved, current=held, called=held if name is UNSET else name)

    return on(cell, body)


def rename(cell: CellArg, name: nu.StrArg) -> nu.Nu:
    """Rename the entry a cell was reached through. The node is the same; its id and prog stay.

    One commit: the name on the entry, moved in ``by_name``, the node's
    ``modified_at`` stamped, every parent's ``version`` +1. Cost: O(depth),
    about 6 keys written.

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
            return (
                names.del_item(current)
                >> names.set_item(name, node)
                >> at.name.set(name)
                >> _edited(node)
            )

        return (
            not_root(node, "renamed")
            >> name_spelled(name)
            >> node_known(node)
            >> _entry_live(container, node)
            >> name_free(container, name, owner=node)
            >> nu.let(renamed, current=at.name)
        )

    return on(cell, body)


def remove(cell: CellArg) -> nu.Nu:
    """Remove a cell softly, like ``rm``: the entry it was reached through is stamped.

    One commit: ``removed_at`` on the entry, its name freed in the plane,
    the removal logged in ``Space.removed`` (``<container>/<node>``), the
    plane's ``modified_at`` stamped and ``version`` +1. A plane takes
    everything below it along: nothing below is written, its chain passes
    the stamp. A linked cell leaves only that plane; it is gone once every
    entry of it is stamped. The node, its runs, state and content stay,
    readable. The dispatcher stops runs whose chain passes the stamp. Told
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
                >> _touched(container)
                >> _told(kind, "removed")
            )

        return (
            not_root(node, "removed")
            >> node_known(node)
            >> _entry_live(container, node)
            >> refuse(
                Space.nodes[node].system.fallback(False),
                Refused,
                kind,
                " ",
                node,
                " is a system ",
                kind,
            )
            >> nu.let(stamp, now=nustd.time.time())
        )

    return on(cell, body)


def restore(cell: CellArg) -> nu.Nu:
    """Bring back a cell removed by itself: the stamp cleared, back where it was.

    Takes back what :func:`remove` wrote: the stamp erased, the name back
    in the plane's index, the log entry dropped. The entry keeps its
    position. A plane brings back everything below it (nothing below was
    stamped by its removal); what was removed below it on its own stays
    removed. A cell's ``prog_version`` +1, so its plane's live run runs it
    again. The plane's ``modified_at`` stamped and ``version`` +1. Told to
    telemetry. Cost: O(depth), about 7 keys written.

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
            >> refuse(
                listed.contains(node).not_(),
                Missing,
                kind,
                " ",
                node,
                " is not on plane ",
                container,
            )
            >> refuse(
                unstamped.and_(above != ""),
                Refused,
                kind,
                " ",
                node,
                " went with ",
                above,
                ": restore that one",
            )
            >> refuse(unstamped, Refused, kind, " ", node, " is not removed")
            >> refuse(above != "", Removed, "plane ", container, " is removed")
            >> name_free(container, at.name)
        )
        version = Space.nodes[node].prog_version
        rerun = nu.IfDo(Space.nodes[node].kind == CELL, version.set(version.fallback(0) + 1))
        writes = (
            at.removed_at.erase()
            >> Space.indexes.by_name[container].ids.set_item(at.name, node)
            >> Space.removed.del_item(nu.Str(container) + "/" + nu.Str(node))
            >> rerun
            >> _touched(container)
            >> _told(kind, "restored")
        )
        return checks >> writes

    return on(cell, body)


def set_prog(cell: CellArg, prog: nu.StrArg, *, fabrics: nu.ListArg[str] | Unset = UNSET) -> nu.Nu:
    """Replace a node's prog, a plane's or a cell's. Live runs keep the old one.

    One commit: prog, fabrics (worked out from the prog, which builds it in
    this process), ``prog_version`` +1, ``modified_at``, every parent's
    ``version`` +1. Nothing validates: a prog that does not build stores
    fine and uses no fabric. Cost: O(depth), about 5 keys written.

    Worked out here, the build runs inside the caller's commit. A caller
    that brackets it works the fabrics out first, in its own step outside
    the bracket, and passes ``fabrics=``.

    Raises:
        Missing: No node with that id.
        Removed: It is removed.
    """

    def body(node: nu.Str, container: nu.Str) -> nu.Nu:
        row = Space.nodes[node]

        def written(used: nu.ListArg[str]) -> nu.Nu:
            return (
                row.prog.set(prog)
                >> row.fabrics.set(used)
                >> row.prog_version.set(row.prog_version.fallback(0) + 1)
                >> _edited(node)
            )

        checked = node_live(node)
        if fabrics is not UNSET:
            return checked >> written(fabrics)
        return checked >> nu.let(
            written,
            used=nu.TryCatch(
                GetFabricsList(
                    nu.MSource(prog).construct(scope={"plane": container, "cell": node})
                ),
                errors=nu.meta.ConstructionError,
                catch=nu.Literal([]),
            ),
        )

    return on(cell, body)


def set_meta(cell: CellArg, fields: nu.DictArg[str, Any]) -> nu.Nu:
    """Merge ``fields`` into a node's free meta dict, shallow. Cost: O(fields + depth).

    Raises:
        Missing: No node with that id.
        Removed: It is removed.
    """

    def body(node: nu.Str, _container: nu.Str) -> nu.Nu:
        return node_live(node) >> Space.nodes[node].meta.update(fields) >> _edited(node)

    return on(cell, body)


def set_icon(cell: CellArg, icon: nu.StrArg) -> nu.Nu:
    """Set a node's icon: ``lucide:<name>``, ``emoji:<char>``, ``gricon:<seed>`` or ``""``. Cost: O(depth).

    Raises:
        Missing: No node with that id.
        Removed: It is removed.
        Refused: An icon spelled otherwise.
    """

    def body(node: nu.Str, _container: nu.Str) -> nu.Nu:
        return (
            node_live(node)
            >> _icon_spelled(icon)
            >> Space.nodes[node].icon.set(icon)
            >> _edited(node)
        )

    return on(cell, body)


def set_classes(cell: CellArg, classes: nu.ListArg[str]) -> nu.Nu:
    """Set a node's classes, the tags selectors match on: names, eg ``["web"]``. Cost: O(depth).

    Raises:
        Missing: No node with that id.
        Removed: It is removed.
        TypeError: Classes spelled wrong.
    """

    def body(node: nu.Str, _container: nu.Str) -> nu.Nu:
        return (
            node_live(node)
            >> _classes_spelled(classes)
            >> Space.nodes[node].classes.set(nu.ToList(classes))
            >> _edited(node)
        )

    return on(cell, body)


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


def exists(cell: CellArg, *, removed: nu.BoolArg = False) -> nu.Bool:
    """Whether the cell is in the space. A read, never raises.

    An id: its node is reachable through live entries (any of its links).
    A :class:`CellRef`: every entry along the chain through the entry it
    reaches is live, False for a path that finds nothing. ``removed=True``
    counts a removed node as well: only its node is asked for. Cost:
    O(depth), O(links * depth) for an id.
    """
    if isinstance(cell, CellRef):
        # A path that finds nothing is not there: resolving it raises Missing.
        found = Space.nodes.contains(cell.id).and_(
            nu.Bool(removed).or_(_chain_live(chain_term(cell)))
        )
        return nu.Bool(nu.TryCatch(found, errors=(Missing,), catch=lambda _: nu.Literal(False)))
    return Space.nodes.contains(cell).and_(nu.Bool(removed).or_(alive(cell)))


def title(cell: CellArg) -> nu.Str:
    """What a list or a header shows for a cell: its name, ``Untitled`` for root. Cost: O(links).

    A removed cell keeps its name.

    Raises:
        Missing: No node with that id.
    """

    def body(node: nu.Str, container: nu.Str) -> nu.Nu:
        shown = nu.If(nu.Str(node) == ROOT, UNTITLED, entry(container, node).name.fallback(""))
        return nu.Str(
            Require(Space.nodes.contains(node), shown, text("no cell ", node), exc_cls=Missing)
        )

    return nu.Str(on(cell, body))


def children(plane: CellArg) -> nu.List:
    """A plane's live children, cells and planes, in order. A read: ``[]`` for a plane with none.

    Cost: O(the plane's entries), live and stamped.
    """
    node = plane.id if isinstance(plane, CellRef) else plane
    listed: LogDictRef = Space.entries[node].children  # type: ignore[assignment]
    live = reduce(
        lambda kept, n: nu.If(stamped(node, n), kept, nu.List(kept) + nu.List.of(n)),
        keys_of(listed),
        nu.Literal([]),
    )
    return nu.List(live)


def on_change(plane: CellArg) -> nu.Nu:
    """A watch over a node's row: every slot, ``version`` included. One kv subscription.

    For a plane, ``version`` moves on every write to one of its entries and
    every write to one of its cells, so this fires on those too. Never raises.
    """
    node = plane.id if isinstance(plane, CellRef) else plane
    return Space.nodes[node].on_change()


def on_children_change(plane: CellArg) -> nu.Nu:
    """A watch over a plane's entries: one added, moved in or out, reordered, renamed, stamped.

    One kv subscription. Not on a child's node: a prog edit is that child's
    :func:`on_change`, and its plane's ``version``. Never raises.
    """
    node = plane.id if isinstance(plane, CellRef) else plane
    return Space.entries[node].children.on_change()
