"""The viewer feed: one arm per open pane, each writing to its own pane node. Host only.

**Which planes are open** is the tab's pane order,
``Conn.connections[sid].order``, written by the device from the browser's
``planes.open``. One arm per open of a pane, under ``ReconcileLatestEach``:
a pane opened gets its arm, a pane closed has its arm cancelled and drained,
and the other panes' arms are untouched.

**An arm is one open, not one plane.** Each arm is keyed by the plane and
its pane's ``opened`` token, minted every time the pane opens. The browser
drops a closed pane's node at once, and a close and reopen sent back to back
can leave the order reading the same by the time the reconcile reads it: keyed
on the plane alone, the arm would live on and never ship the node again.
Keyed on the open, the reopen is a new element, so the old arm is cancelled
and drained (its erase goes first) and a new one ships the pane whole.

**A pane is its own node**, ``viewer/panes/<plane>``
(:func:`~nuspace.web.viewer.ref.pane_ref`). Its arm's first write mounts
it, and the arm erases it on its way out, however it goes, so a closed pane
leaves nothing behind. Everything the pane shows rides that node, and
everything it says too: its events are subscribed inside the arm, on the
pane's own path, so none carries a ``plane_id`` and a late event for a
closed pane has nobody listening.

Two families per pane:

- **browser to store.** A pane event runs one op on the pane's plane or
  on one of its cells. A failure toasts on the tab
  (:meth:`~nuspace.web.utils.Arms.event`).
- **store to browser.** Four watches, each shipping what it changes and
  nothing more: the head (name, icon, key, ``system`` and the web flags), the
  cells with their layout (the plane's ``version``, which counts every write
  to its cells, and the layout's own writes), the statuses and the trail. So
  a rename never reships a cell's source, and a cell edit never reships the
  head.

**The layout ships with the cells.** One ``set_cells`` holds the cells and
the layout drawing them, read in one commit: the layout through
:func:`nuspace.web.layout.get`, which reconciles it with those cells and
heals the stored slot when it differs. The pane is the only caller of
``get``, on open and on every reship (the plane's ``version`` or a layout
write), so a change is reconciled once per open plane. A heal is itself a
layout write, so it reships once more, and that ``get`` finds nothing to
change and writes nothing. Two layout events, ``layout.set`` (rows, one
commit) and ``layout.transfer`` (two, :func:`nuspace.web.layout.transfer`);
``cell.create`` carries the rows with its new cell in place.

**A pane with nothing to draw is told why.** A plane not in the space, or
removed, ships ``set_absent`` ``missing``; one with no web row
``headless``. The head watch decides it, so a plane removed from another
tab turns its pane absent, and a restore brings the head back.

**Statuses come from records, never stored.** A pane shows the plane run
nav keeps for it (``Pane.plane_run``), so two tabs on one plane each see
their own. Per cell: its newest cell run in that run, one seek on its
history list. Live and not started is starting, live and started is
running. Ended, it is idle when it exited ``ok``, stopped when
``interrupted`` or ``killed``, failed (with its error) when ``failed``. No
run, or no cell run of the cell, is idle. They ship again when the pane's
run changes, the plane's cells change, one of the run's cell runs comes or
goes, or one of its live cell runs starts: one small arm per live cell run
watches its ``started_at``.

**The trail is read here, not off the sidebar.** The sidebar ships only the
branches a tab has open, so a pane under a closed branch would lose its
crumbs. The pane climbs ``parent`` itself (:func:`trail`), on any rename or
move anywhere. Level, no re-checks: a missed notification leaves the display
stale until the next change.

**The transfer targets are asked for, never watched.** A pane's
``cell.targets`` (its cell's "Move to plane" picker opening) is answered
once with :func:`transfer_targets` on that pane: every web plane that is
editable, not removed and not a system plane. The core op does not read
``editable``; this list is where the web keeps to it.

**A cell's info is asked for, never watched.** A pane's ``cell.info``
(the cell's menu opening) is answered once with :func:`cell_info` on that
pane: the cell's own row, and its newest cell run in the pane's plane run,
the same one its status reads. Nothing about it ships for a closed menu. A
pane's ``plane.info`` (its ``...`` opening) is answered the same way with
:func:`plane_info`: the plane's row and the plane run the pane follows.

**A cell's classes are its node's.** Each shipped cell carries
``Node.classes``, what its install or its author gave it, and not its spec,
so the browser binds behaviour to a class and never to who made a cell.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nuspace
from nuspace.ops.brackets import atomic
from nuspace.ops.interactions import Fabrics
from nuspace.shapes import (
    EXIT_CANCELLED,
    EXIT_FAILED,
    EXIT_INTERRUPTED,
    EXIT_KILLED,
    EXIT_LOST,
    EXIT_REVOKED,
    Space,
)
from nuspace.shapes.node import CELL, ROOT
from nuspace.specs import registered_name
from nuspace.utils import keys_of
from nuspace.utils.tree import entry, parent_of
from nuspace.web import layout
from nuspace.web import ops as web
from nuspace.web.layout.model import LayoutSwapped
from nuspace.web.shapes import VIEWER_INSPECTOR, Conn, Web
from nuspace.web.utils import Arms, field_dict, field_dicts, field_str, placed
from nuspace.web.viewer import interactions
from nuspace.web.viewer.interactions import (
    ABSENT_MISSING,
    STATE_FAILED,
    STATE_IDLE,
    STATE_RUNNING,
    STATE_STARTING,
    STATE_STOPPED,
)
from nuspace.web.viewer.ref import pane_ref


if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Sequence

    from nuspace.specs import CellSpec, PlaneSpec
    from nustd.ui.core import Ref


__all__ = [
    "PROGRAM",
    "WEB_FLAGS",
    "cell_info",
    "plane_cells",
    "plane_head",
    "plane_info",
    "statuses",
    "trail",
    "transfer_targets",
    "viewer_feed",
]


#: What a cell made from no CellSpec starts as: a program that runs and draws, not an empty one that fails.
PROGRAM = """\
import nustd
out = nustd.ui.TextRef("out").set("Hello, cell!")
"""

#: The web flags a ``plane.web`` event may set, each with how its value reads.
WEB_FLAGS = {"editable": nu.Bool, "width": nu.Str}

#: Between a pane id and its ``opened`` token in an arm's key. Never in an
#: id, which is key chars only.
_OPEN = ":"


def _cell_ids(plane: nu.StrArg) -> nu.Nu:
    """A plane's live cell ids, child planes left out, in order. ``[]`` for a plane with no node."""
    kids = nuspace.plane.children(plane)
    return kids.iter().filter(lambda n: Space.nodes[nu.Str(n)].kind == CELL).to_list()


# --- What the browser is handed: bare reads ----------------------------------


def plane_cells(plane: nu.StrArg) -> nu.List:
    """A plane's cells as ``{id, name, source, draws, classes}``, in order. Bare read.

    ``name`` is its name in this plane. ``draws`` is whether its prog
    draws (``"ui"`` among its fabrics). ``classes`` are its node's. Its
    spec stays home: the browser binds to classes, never to a spec.
    Cost: O(cells), a few reads each.
    """

    def cell(at: nu.Nu) -> nu.Dict:
        cid = nu.Str(at)
        row = Space.nodes[cid]
        return nu.Dict.of(
            id=cid,
            name=entry(plane, cid).name.fallback(""),
            source=nu.str(row.prog.fallback("")),
            draws=nu.List(row.fabrics.fallback([])).contains("ui"),
            classes=row.classes.fallback([]),
        )

    return nu.List(_cell_ids(plane)).iter().map(cell).to_list()


def _pane_run(sid: nu.StrArg, pane: nu.StrArg) -> nu.Str:
    """The run nav keeps for the tab's pane, ``""`` for none."""
    return nu.Str(Conn.connections[sid].panes[pane].run.fallback(""))


def cell_info(
    sid: nu.StrArg,
    pane: nu.StrArg,
    plane: nu.StrArg,
    cell: nu.StrArg,
    specs: Iterable[CellSpec] = (),
) -> nu.Dict:
    """What one cell is and how it last ran, as a ``cell.info`` is answered. Bare read.

    ``{cell_id, name, spec, label, icon, version, created_at, modified_at,
    run}``. ``name`` is its name in ``plane``. ``spec`` is the name of the
    spec it was made from, ``label`` and ``icon`` that spec's as installed,
    ``""`` for none or one not installed. ``version`` counts its prog
    writes. Times are epoch seconds, ``0`` for never.

    ``run`` is its exec in the run the tab's pane follows, the one its
    status is read off: ``{id, version, by, created_at, started_at,
    ended_at, exit, error}``, ``id`` (the exec's latest attempt) of ``""``
    when it has none there; ``by`` is the run's. Cost: O(1), a few reads.
    """
    installed = list(specs)
    labels = {registered_name(s): s.label for s in installed}
    icons = {registered_name(s): s.icon or "" for s in installed}
    row = Space.nodes[cell]
    made = nu.Str(row.spec.fallback(""))
    run = _pane_run(sid, pane)
    ex = Space.execs[run].cells[cell]
    known = nu.Bool(nu.If(run == "", False, ex.started_at.exists()))
    last = nu.If(
        known,
        nu.Dict.of(
            id=ex.attempt.fallback(""),
            version=ex.version.fallback(0),
            by=Space.runs[run].by.fallback(""),
            created_at=ex.started_at.fallback(0.0),
            started_at=ex.started_at.fallback(0.0),
            ended_at=ex.ended_at.fallback(0.0),
            exit=ex.exit.fallback(""),
            error=ex.error.fallback(""),
        ),
        _no_run(),
    )
    return nu.Dict.of(
        cell_id=cell,
        name=entry(plane, cell).name.fallback(""),
        spec=made,
        label=nu.Switch(made, labels, default=""),
        icon=nu.Switch(made, icons, default=""),
        version=row.prog_version.fallback(0),
        created_at=row.created_at.fallback(0.0),
        modified_at=row.modified_at.fallback(0.0),
        run=last,
    )


def _no_run() -> nu.Dict:
    """A run info for no run: ``id`` of ``""``, every other field empty."""
    return nu.Dict.of(
        id="",
        version=0,
        by="",
        created_at=0.0,
        started_at=0.0,
        ended_at=0.0,
        exit="",
        error="",
    )


def plane_info(
    sid: nu.StrArg, pane: nu.StrArg, plane: nu.StrArg, specs: Iterable[PlaneSpec] = ()
) -> nu.Dict:
    """What the pane's plane is and how it runs in this pane, as a ``plane.info`` is answered. Bare read.

    ``{plane_id, spec, label, prog, classes, cells, children, created_at,
    modified_at, run}``. ``spec`` is the name of the PlaneSpec it was made
    from, ``label`` that spec's as installed, ``""`` for none or one not
    installed. ``prog`` is its prog's source, ``classes`` its classes.
    ``cells`` and ``children`` count its live cells and the planes inside
    it. Times are epoch seconds, ``0`` for never. The inspector shows it
    whole; the web viewer's ``...`` menu asks for it.

    ``run`` is the run the tab's pane follows, the one its cells' statuses
    are read off: ``{id, version, by, created_at, started_at, ended_at,
    exit, error}`` (``version`` the prog version it started with), ``id``
    of ``""`` for none (an inspector pane runs nothing). Cost: O(the
    plane's entries), a few reads each.
    """
    labels = {registered_name(s): s.label for s in specs}
    row = Space.nodes[plane]
    made = nu.Str(row.spec.fallback(""))
    run = _pane_run(sid, pane)
    pr = Space.runs[run]
    kids = nu.List(nuspace.plane.children(plane))
    cells = nu.List(_cell_ids(plane)).len()
    return nu.Dict.of(
        plane_id=plane,
        spec=made,
        label=nu.Switch(made, labels, default=""),
        prog=nu.str(row.prog.fallback("")),
        classes=row.classes.fallback([]),
        cells=cells,
        children=kids.len() - cells,
        created_at=row.created_at.fallback(0.0),
        modified_at=row.modified_at.fallback(0.0),
        run=nu.If(
            nu.If(run == "", False, Space.runs.contains(run)),
            nu.Dict.of(
                id=run,
                version=pr.version.fallback(0),
                by=pr.by.fallback(""),
                created_at=pr.created_at.fallback(0.0),
                started_at=pr.started_at.fallback(0.0),
                ended_at=pr.ended_at.fallback(0.0),
                exit=pr.exit.fallback(""),
                error=pr.error.fallback(""),
            ),
            _no_run(),
        ),
    )


def plane_head(plane: nu.StrArg) -> nu.Dict:
    """``{absent, title, icon, system, editable, width, viewer}`` for a pane on a plane. Bare read.

    ``absent`` says why the pane has nothing to draw, ``""`` when it has:
    :data:`ABSENT_MISSING` for no plane or a removed one. Every plane in
    the space has a view (no "on the web" flag): ``viewer`` says which
    draws it, ``web`` or ``inspector`` (:func:`nuspace.web.viewer_of`,
    picked by ``Node.fabrics``). ``title`` is its name (canonical entry),
    ``system`` whether remove refuses it, ``editable`` and ``width`` its
    view (:func:`nuspace.web.view`). Cost: O(depth + the plane's entries),
    a few reads.
    """
    row, flags = Space.nodes[plane], web.view(plane)
    there = nuspace.cell.exists(plane).and_(row.kind == "plane")
    return nu.Dict.of(
        absent=nu.If(there, "", ABSENT_MISSING),
        title=entry(parent_of(plane), plane).name.fallback(""),
        icon=row.icon.fallback(""),
        system=row.system.fallback(False),
        editable=flags["editable"],
        width=flags["width"],
        viewer=nu.If(there, web.viewer_of(plane), VIEWER_INSPECTOR),
    )


def transfer_targets() -> nu.List:
    """``{id, title, icon}`` for every plane a cell can be transferred to, in view row order. Bare read.

    A plane with a view row (``Web.views``, one written by ``set_view``, a
    spec's web options or a layout) that is editable, not removed and not a
    system plane. What a ``cell.targets`` ask is answered with; the browser
    leaves the cell's own plane out. Cost: O(view rows), a few reads each,
    never the space's size.
    """

    def target(at: nu.Nu) -> nu.Bool:
        plane = nu.Str(at)
        editable = nu.Bool(nu.Dict(web.view(plane))["editable"])
        row = Space.nodes[plane]
        system = nu.Bool(row.system.fallback(False))
        kind = (row.kind.fallback("") == "plane").and_(system.not_())
        return kind.and_(editable).and_(nuspace.cell.exists(plane))

    def look(at: nu.Nu) -> nu.Dict:
        plane = nu.Str(at)
        title = entry(parent_of(plane), plane).name.fallback("")
        return nu.Dict.of(id=plane, title=title, icon=Space.nodes[plane].icon.fallback(""))

    return nu.List(keys_of(Web.views)).iter().filter(target).map(look).to_list()


class _Climb(nu.Shape):
    """A climb up: the plane it stands on, the crumbs gathered above the start."""

    at = nu.StrRef.slot()
    crumbs = nu.ObjectRef.slot()


def trail(plane: nu.StrArg, *, into: nu.Ref) -> nu.Nu:
    """The planes above ``plane``, top first, as ``{id, title}``, set into ``into``. Bare term.

    Climbs each plane's one parent up to root, root left out: ``[]`` for a
    top level plane and for no plane. Never the sidebar's tree, which holds
    only the branches a tab has open. Cost: O(depth), a few reads a level.
    """
    at, crumbs = _Climb.at, _Climb.crumbs
    above = parent_of(at)
    crumb = nu.Dict.of(id=nu.Str(at), title=entry(above, at).name.fallback(""))
    step = crumbs.set(nu.List.of(crumb) + nu.List(crumbs)) >> at.set(above)
    climb = nu.WhileDo((at != "").and_(at != ROOT), step)
    start = parent_of(plane)
    return nu.let(_Climb, climb >> into.set(nu.List(crumbs)), at=start, crumbs=nu.List.create())


#: How an ended exec reads in the browser. ``lost`` (left by a crashed
#: kernel) shows as failed; asked ends (``interrupted``, ``killed``,
#: ``cancelled``, ``revoked``) as stopped; ``ok`` as idle.
_ENDED = {
    EXIT_FAILED: STATE_FAILED,
    EXIT_LOST: STATE_FAILED,
    EXIT_INTERRUPTED: STATE_STOPPED,
    EXIT_KILLED: STATE_STOPPED,
    EXIT_CANCELLED: STATE_STOPPED,
    EXIT_REVOKED: STATE_STOPPED,
}


def statuses(plane: nu.StrArg, run: nu.StrArg) -> nu.List:
    """A plane's cells as ``{cell_id, state, error}`` in one run, in order. Bare read.

    Per cell, its exec in the run (``Space.execs[run].cells[cell]``, the
    newest attempt), one point read: never a walk of the run's execs. Live
    is running. Ended, it reads by its exit (:data:`_ENDED`, else idle),
    failed with its error. No exec yet: starting while the run is live
    (the prog has not reached it), idle once the run is over. A ``run`` of
    ``""`` is every cell idle. Cost: O(cells), a few reads each.
    """
    sheet = Space.execs[run]
    going = nu.Bool(
        nu.If(Space.runs.contains(run), Space.runs[run].ended_at.exists().not_(), False)
    )

    def status(at: nu.Nu) -> nu.Dict:
        cell = nu.Str(at)
        ex = sheet.cells[cell]
        live = nu.Bool(nu.If(sheet.live.exists(), sheet.live.contains(cell), False))
        ended = nu.Str(nu.Switch(ex.exit.fallback(""), _ENDED, default=STATE_IDLE))
        none = nu.If(going, STATE_STARTING, STATE_IDLE)
        said = nu.Str(nu.If(live, STATE_RUNNING, nu.If(ex.started_at.exists(), ended, none)))
        return nu.Dict.of(
            cell_id=cell,
            state=said,
            error=nu.If(said == STATE_FAILED, ex.error.fallback(""), ""),
        )

    def idle(at: nu.Nu) -> nu.Dict:
        return nu.Dict.of(cell_id=at, state=STATE_IDLE, error="")

    cells = nu.List(_cell_ids(plane)).iter()
    return nu.List(nu.If(nu.Str(run) == "", cells.map(idle).to_list(), cells.map(status).to_list()))


# --- Shipping ------------------------------------------------------------------


def _head(arms: Arms, pane: Ref, plane: nu.Str) -> nu.Nu:
    """The pane's head, or why it has none, shipped again on what changes it.

    Watched on the plane's node, its own entry, its view, and removal
    stamps anywhere, so a plane that lands after its pane opened, is
    renamed, is removed or comes back (itself or with a plane above it) is
    heard. A write to another plane's entries or cells is not.
    """

    def show(held: nu.ObjectRef) -> nu.Nu:
        got = nu.Dict(held)
        why = nu.Str(got["absent"])
        shown = interactions.set_head(
            pane,
            title=nu.Str(got["title"]),
            icon=nu.Str(got["icon"]),
            system=nu.Bool(got["system"]),
            editable=nu.Bool(got["editable"]),
            width=nu.Str(got["width"]),
            viewer=nu.Str(got["viewer"]),
        )
        return nu.IfDo(why == "", shown, interactions.set_absent(pane, why))

    ship = nu.let(show, held=atomic(plane_head(plane)))
    changes = [
        # Every field of its node, ``version`` included: a cell added or edited may change the viewer.
        atomic(Space.nodes.on_descendants_change(plane, "*")),
        # The entry it sits in: added or dropped, then its name.
        atomic(Space.entries.on_descendants_change("*", "children", plane)),
        atomic(Space.entries.on_descendants_change("*", "children", plane, "name")),
        # A removal or a restore, its own or a plane's above it, which takes it along.
        atomic(Space.entries.on_descendants_change("*", "children", "*", "removed_at")),
    ]
    # The view's flags, not the whole row: a layout write never reships the head.
    changes.extend(atomic(Web.views.on_descendants_change(plane, f)) for f in WEB_FLAGS)
    return arms.states("head", changes, ship)


def _cells(arms: Arms, pane: Ref, plane: nu.Str) -> nu.Nu:
    """The pane's cells and their layout, one commit, shipped again on every cell write or layout write.

    A cell write moves the plane's ``version``; a layout write is the
    layout's own. The layout is :func:`nuspace.web.layout.get`'s, which may
    heal the slot: its write wakes this once more, and that pass writes
    nothing.
    """

    def ship(rows: nu.ObjectRef) -> nu.Nu:
        def send(cells: nu.ObjectRef) -> nu.Nu:
            read = layout.get(plane, into=rows) >> cells.set(plane_cells(plane))
            return atomic(read) >> interactions.set_cells(pane, nu.List(cells), nu.List(rows))

        return nu.let(send, cells=[])

    changes = [
        atomic(Space.nodes.on_descendants_change(plane, "version")),
        atomic(Web.views[plane].layout.on_change()),
    ]
    return arms.states("cells", changes, nu.let(ship, rows=[]))


def _trail(arms: Arms, pane: Ref, plane: nu.Str) -> nu.Nu:
    """The pane's trail, shipped again when a plane above it is renamed or moved.

    Heard broadly: which planes sit above this one is itself what a move
    changes, so there is no fixed set of rows to watch, and any entry's
    name or any parent index write wakes it. A wake is one climb, O(depth),
    and ships only a trail that changed.
    """
    changes = [
        # A rename or a move writes an entry; a move also the planes' parent index.
        atomic(Space.entries.on_descendants_change("*", "children", "*", "name")),
        atomic(Space.indexes.by_node.on_descendants_change("*", "ids")),
    ]
    return arms.distinct(
        "trail",
        changes,
        lambda into: atomic(trail(plane, into=into)),
        lambda held: interactions.set_trail(pane, nu.List(held)),
    )


def _status(arms: Arms, pane: Ref, sid: nu.StrArg, pane_id: nu.Str, plane: nu.Str) -> nu.Nu:
    """The statuses, following the pane's run, shipped again on what changes them.

    No run yet reads ``""``: every cell idle, so a pane nav has not brought
    up (an inspector pane, which never gets one) is still answered. Per run:
    the plane's ``version`` (cells added, removed, edited), the run's row
    (started, ended), its live set, and each exec's start and end. Output
    flushes are never heard.
    """

    def watch(at: nu.Nu) -> nu.Nu:
        run = nu.Str(at)
        sheet = Space.execs[run]
        read = nu.If(nuspace.cell.exists(plane), statuses(plane, run), [])
        ship = nu.let(lambda held: interactions.set_status(pane, held), held=atomic(read))
        changes = [
            atomic(Space.nodes.on_descendants_change(plane, "version")),
            atomic(Space.runs.on_descendants_change(run, "started_at")),
            atomic(Space.runs.on_descendants_change(run, "ended_at")),
            atomic(Space.execs.on_descendants_change(run, "live", "*")),
            atomic(sheet.cells.on_descendants_change("*", "started_at")),
            atomic(sheet.cells.on_descendants_change("*", "ended_at")),
        ]
        return arms.states("status", changes, ship)

    run_of = Conn.connections[sid].panes[pane_id].run
    followed = nu.ReconcileLatest(atomic(run_of.fallback("")), atomic(run_of.on_change()), watch)
    return arms.guard(followed, "status")


def _inspected(
    arms: Arms,
    pane: Ref,
    sid: nu.StrArg,
    pane_id: nu.Str,
    plane: nu.Str,
    planes: Sequence[PlaneSpec],
) -> nu.Nu:
    """The inspector's data: the plane's info, pushed while the inspector draws the pane.

    The inspector is read-only and asks nothing, so its pane is handed
    :func:`plane_info` (the plane's info and prog; its cells ride
    ``set_cells``) on open and again on every write to the plane or its
    entries. A web-viewer pane gets nothing here: its ``...`` menu asks.
    Follows the viewer as it changes (a first drawing cell added flips it).
    """

    def kind(at: nu.Nu) -> nu.Nu:
        inspected = nu.Str(at) == VIEWER_INSPECTOR
        info = plane_info(sid, pane_id, plane, planes)
        ship = nu.let(
            lambda held: interactions.set_plane_info(pane, nu.Dict(held)), held=atomic(info)
        )
        # Every field of its node: ``version`` moves on any write to its entries or cells.
        changes = [atomic(Space.nodes.on_descendants_change(plane, "*"))]
        return nu.IfDo(inspected, arms.states("inspected", changes, ship))

    viewer = nu.If(nuspace.cell.exists(plane), web.viewer_of(plane), "")
    changed = Space.nodes.on_descendants_change(plane, "version")
    return arms.guard(nu.ReconcileLatest(atomic(viewer), atomic(changed), kind), "inspected")


# --- Events ----------------------------------------------------------------------


def _rerun(sid: nu.StrArg, pane: nu.StrArg) -> nu.Nu:
    """The tab's pane runs again when its run is over, so a cell made or edited there runs.

    nav starts a run only when a pane opens or its restart token moves, so
    the device asks for one itself (:func:`~nuspace.web.restart_pane`)
    once the pane's run ended. A live run is its prog's: the reconcile
    starts a new cell and restarts an edited one. No run recorded yet is
    nav's: it is starting one (or the pane is an inspector's, which runs
    nothing). The pane gone, nothing. One Conn commit, reading Space.

    It decides in its own commit, after the cell's: an edit landing after the
    last cell ended but before the kernel writes the run's end is read as
    live, so the prog never sees the edit and the cell waits for a manual
    restart. A narrow window, accepted with this design.
    """
    panes = Conn.connections[sid].panes
    run = nu.Str(panes[pane].run.fallback(""))
    ended = nu.If(run == "", False, Space.runs[run].ended_at.exists())
    over = panes.contains(pane).and_(ended)
    return atomic(nu.IfDo(over, web.restart_pane(sid, pane)))


def _create(
    arms: Arms, specs: Sequence[CellSpec], sid: nu.StrArg, pane: nu.Str, plane: nu.Str, event: nu.Nu
) -> nu.Nu:
    """A cell from the CellSpec ``name`` names, or the starter program for an unknown or empty one, then its rows.

    A spec's cell is its install's: its source, name and classes, ``web``
    among them when it draws. The starter cell gets ``web`` here, so the
    ``.web`` rule wraps it when a pane runs it.

    The browser sends a throwaway ``token``, never an id, and its ``rows``
    hold the token where the new cell sits. The cell lands first (its own
    commits), then the layout is set to ``rows``, the token read as the id
    it got (another commit), then the tab is told what was made
    (:meth:`~nuspace.web.utils.Arms.created`). A pane whose run is over
    runs again (:func:`_rerun`). ``rows`` is read before anything is
    written, so a malformed event writes nothing.
    """
    from nuspace.web.rules import CLASS  # rules imports the shell, which imports this module

    name, token = field_str(event, "name"), field_str(event, "token")

    def made(id_into: nu.Ref, name_into: nu.Ref) -> nu.Nu:
        def starter(fabrics: nu.ObjectRef) -> nu.Nu:
            return atomic(
                # ``name`` names a spec, not the cell: the starter cell is named by its id.
                nuspace.cell.add(
                    plane,
                    PROGRAM,
                    classes=[CLASS],
                    fabrics=nu.Object(fabrics),
                    id_into=id_into,
                    name_into=name_into,
                )
            )

        known = {
            registered_name(s): s.install(
                s, parent=plane, name=None, id_into=id_into, name_into=name_into
            )
            for s in specs
        }
        return nu.SwitchDo(
            name, known, default=nu.let(starter, fabrics=Fabrics(PROGRAM, plane, ""))
        )

    def placed_in(rows: nu.ObjectRef) -> nu.Nu:
        def laid(cell: nu.Str) -> nu.Nu:
            swapped = nu.List(LayoutSwapped(nu.List(rows), token, cell))
            return atomic(layout.set(plane, swapped)) >> _rerun(sid, pane)

        return arms.created(sid, token, made, laid)

    return nu.let(placed_in, rows=field_dicts(event, "rows"))


def _update(sid: nu.StrArg, pane: nu.Str, cell: nu.Str, event: nu.Nu) -> nu.Nu:
    """A cell's prog replaced, its fabrics worked out first, outside the commit.

    A pane whose run is over runs again (:func:`_rerun`).
    """
    source = field_str(event, "source")

    def on(held: nu.ObjectRef) -> nu.Nu:
        plane = nu.Str(held)

        def write(fabrics: nu.ObjectRef) -> nu.Nu:
            return atomic(nuspace.cell.set_prog(cell, source, fabrics=nu.Object(fabrics)))

        return nu.let(write, fabrics=Fabrics(source, plane, cell)) >> _rerun(sid, pane)

    return nu.let(on, held=atomic(parent_of(cell)))


def _web_flags(plane: nu.Str, event: nu.Nu) -> nu.Nu:
    """The plane's web flags the event gives, set in one commit. An unknown flag raises."""
    flags = field_dict(event, "flags")
    unknown = (
        nu.list(flags.keys()).iter().filter(lambda k: nu.List.of(*WEB_FLAGS).contains(k).not_())
    )
    stray = nu.Int(nu.Count(unknown)) > 0
    given = {
        flag: nu.IfDo(flags.contains(flag), web.set_view(plane, **{flag: read(flags[flag])}))
        for flag, read in WEB_FLAGS.items()
    }
    writes = nu.Sequential(*given.values())
    bad = nu.Raise("malformed event: web flags are editable, width", exc_cls=ValueError)
    return nu.IfDo(stray, bad, atomic(writes))


def _transfer(cell: nu.StrArg, plane: nu.StrArg, rows: nu.ListArg[dict]) -> nu.Nu:
    """A cell dropped on another plane: ``cell.transfer``, then that plane's rows. Two commits.

    Space then Web: a view write that fails leaves the cell transferred,
    and the target's next ``layout.get`` puts it last. The old plane heals
    on its own next get.
    """
    return atomic(nuspace.cell.transfer(cell, plane)) >> atomic(web.set_view(plane, layout=rows))


def _layout_events(arms: Arms, pane: Ref, plane: nu.Str) -> list[nu.Nu]:
    """Browser to store: the pane's two layout events, each carrying whole rows.

    ``layout.set`` (every reorder, strip, column and resize on the plane, one
    commit) and ``layout.transfer`` (a cell to another plane by
    ``cell.transfer``, then that plane's rows by ``web.set_view``, two
    commits, Space then Web). Each arm's term is a few nodes: every arm is
    compiled with the tab's term when web starts.
    """
    return [
        arms.event(
            "layout_set",
            interactions.on_set_layout(pane),
            lambda ev: atomic(layout.set(plane, field_dicts(ev, "rows"))),
        ),
        arms.event(
            "layout_transfer",
            interactions.on_transfer_layout(pane),
            # The rows read first: a malformed event transfers nothing.
            lambda ev: nu.let(
                lambda rows: _transfer(
                    field_str(ev, "cell_id"), field_str(ev, "plane_id"), nu.List(rows)
                ),
                rows=field_dicts(ev, "rows"),
            ),
        ),
    ]


def _events(
    arms: Arms,
    pane: Ref,
    sid: nu.StrArg,
    pane_id: nu.Str,
    plane: nu.Str,
    specs: Sequence[CellSpec],
    planes: Sequence[PlaneSpec] = (),
) -> list[nu.Nu]:
    """Browser to store: one arm per pane op. A restart is this pane's, not another's."""

    def on_cell(name: str, change: nu.Nu, op: Callable[[nu.Str, nu.Nu], nu.Nu]) -> nu.Nu:
        return arms.event(name, change, lambda ev: op(field_str(ev, "cell_id"), ev))

    return [
        arms.event(
            "rename",
            interactions.on_rename_plane(pane),
            lambda ev: atomic(nuspace.cell.rename(plane, field_str(ev, "title"))),
        ),
        arms.event(
            "icon",
            interactions.on_set_icon(pane),
            lambda ev: atomic(nuspace.cell.set_icon(plane, field_str(ev, "icon"))),
        ),
        arms.event(
            "delete",
            interactions.on_delete_plane(pane),
            lambda _: atomic(nuspace.cell.remove(plane)),
        ),
        arms.event("web", interactions.on_set_web(pane), lambda ev: _web_flags(plane, ev)),
        arms.event(
            "restart_plane",
            interactions.on_restart_plane(pane),
            lambda _: atomic(web.restart_pane(sid, pane_id)),
        ),
        arms.event(
            "create",
            interactions.on_create_cell(pane),
            lambda ev: _create(arms, specs, sid, pane_id, plane, ev),
        ),
        on_cell(
            "update", interactions.on_update_cell(pane), lambda c, ev: _update(sid, pane_id, c, ev)
        ),
        on_cell(
            "delete_cell",
            interactions.on_delete_cell(pane),
            lambda c, _: atomic(nuspace.cell.remove(c)),
        ),
        on_cell(
            "move",
            interactions.on_move_cell(pane),
            lambda c, ev: placed(ev, lambda **at: atomic(nuspace.cell.move(c, **at))),
        ),
        arms.event(
            "plane_info",
            interactions.on_plane_info(pane),
            lambda _: nu.let(
                lambda held: interactions.set_plane_info(pane, nu.Dict(held)),
                held=atomic(plane_info(sid, pane_id, plane, planes)),
            ),
        ),
        arms.event(
            "targets",
            interactions.on_targets(pane),
            lambda _: nu.let(
                lambda held: interactions.set_targets(pane, nu.List(held)),
                held=atomic(transfer_targets()),
            ),
        ),
        on_cell(
            "cell_info",
            interactions.on_cell_info(pane),
            lambda c, _: nu.let(
                lambda held: interactions.set_cell_info(pane, nu.Dict(held)),
                held=atomic(cell_info(sid, pane_id, plane, c, specs)),
            ),
        ),
        on_cell(
            "transfer",
            interactions.on_transfer_cell(pane),
            lambda c, ev: placed(
                ev,
                lambda **at: atomic(nuspace.cell.transfer(c, field_str(ev, "plane_id"), **at)),
            ),
        ),
        on_cell(
            "restart_cell",
            interactions.on_restart_cell(pane),
            lambda c, _: web.restart_cell(sid, pane_id, c),
        ),
    ]


def _pane(
    arms: Arms,
    viewer: Ref,
    sid: nu.StrArg,
    pane_id: nu.Str,
    plane: nu.Str,
    specs: Sequence[CellSpec],
    planes: Sequence[PlaneSpec] = (),
) -> nu.Nu:
    """One open pane, live: its watches and its events, on its own node. Never ends.

    Cancelled when the pane closes, and on its way out it erases its node,
    whatever it drew with it. An erase that cannot reach the tab (it closed,
    which is what cancelled the arm) has nothing left to clean.
    """
    pane = pane_ref(viewer, pane_id)
    live = nu.ParallelAsync(
        _head(arms, pane, plane),
        _cells(arms, pane, plane),
        _status(arms, pane, sid, pane_id, plane),
        _inspected(arms, pane, sid, pane_id, plane, planes),
        _trail(arms, pane, plane),
        *_events(arms, pane, sid, pane_id, plane, specs, planes),
        *_layout_events(arms, pane, plane),
    )
    erased = nu.TryCatch(pane.erase(), catch=lambda _: nu.Noop())
    return nu.TryCatch(live, finally_=erased)


def viewer_feed(
    viewer: Ref,
    sid: nu.StrArg,
    specs: Iterable[CellSpec],
    toasts: Ref,
    planes: Iterable[PlaneSpec] = (),
) -> nu.Nu:
    """The viewer of one tab, live, as one term. Built per tab, never ends.

    Args:
        viewer: The shell's viewer ref, the panes' parent.
        sid: The tab, whose row must exist before this runs.
        specs: The registered CellSpecs, what ``/`` installs and a cell's
            info names its spec by.
        toasts: The tab's toast ref, where a failed event shows.
        planes: The registered PlaneSpecs, what a plane's info names its kind by.
    """
    specs, planes = list(specs), list(planes)
    arms = Arms("pane", toasts)
    tab = Conn.connections[sid]

    def opening(at: nu.Nu) -> nu.Str:
        pane = nu.Str(at)
        return pane + _OPEN + nu.Str(tab.panes[pane].opened.fallback(""))

    def arm(at: nu.Nu) -> nu.Nu:
        pane = nu.Str(nu.Str(at).partition(_OPEN)[0])
        # The pane's plane is fixed for its open: read once.
        return nu.let(
            lambda held: _pane(arms, viewer, sid, pane, nu.Str(held), specs, planes),
            held=atomic(tab.panes[pane].plane.fallback("")),
        )

    listed = nu.If(
        tab.order.exists(), nu.list(tab.order).iter().map(opening).to_list(), nu.Literal([])
    )
    changed = nu.OnAny(tab.order.on_change(), tab.panes.on_descendants_change("*", "opened"))
    panes = nu.ReconcileLatestEach(atomic(listed), atomic(changed), arm)
    viewing = Arms("viewer", toasts)
    return nu.ParallelAsync(viewing.guard(panes, "panes"), _resolving(viewing, viewer))


def _resolving(arms: Arms, viewer: Ref) -> nu.Nu:
    """Browser asks: a ``/c/`` URL to the id it names, answered on the viewer (:func:`nuspace.web.resolve`)."""

    def answer(ev: nu.Nu) -> nu.Nu:
        url = field_str(ev, "url")
        return nu.let(
            lambda held: interactions.set_resolved(viewer, url, nu.Str(held)),
            held=atomic(web.resolve(url)),
        )

    return arms.event("resolve", interactions.on_resolve(viewer), answer)
