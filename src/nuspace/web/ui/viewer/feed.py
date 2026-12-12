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
(:func:`~nuspace.web.ui.viewer.ref.pane_ref`). Its arm's first write mounts
it, and the arm erases it on its way out, however it goes, so a closed pane
leaves nothing behind. Everything the pane shows rides that node, and
everything it says too: its events are subscribed inside the arm, on the
pane's own path, so none carries a ``plane_id`` and a late event for a
closed pane has nobody listening.

Two families per pane:

- **browser to store.** A pane event runs one op on the pane's plane or
  on one of its cells. A failure toasts on the tab
  (:meth:`~nuspace.web.ui.utils.Arms.event`).
- **store to browser.** Watches, each on the keys of what it shows and
  shipping that and nothing more: the head (name, icon, key, ``system`` and
  the web flags), the order (which cells show, their names and the
  layout), one arm per shown cell (its contents), the statuses and the
  trail. So a rename never reships a cell's source, a cell edit reships
  that cell alone, and nothing here wakes on a write to another plane.

**Membership and contents are apart.** The order arm watches the plane's
``Children.modified_at`` (every write to its entries: a cell added,
removed, restored, moved, renamed, linked or transferred) and the layout,
and ships ``set_order``: ids and names in order, and the layout drawing
them, read in one commit through :func:`nuspace.web.ops.layout.get`, which
reconciles it with those cells and heals the stored slot when it differs.
The pane is the only caller of ``get``, so a change is reconciled once per
open plane; a heal is itself a layout write, and the pass it wakes finds
nothing new and ships nothing. One arm per shown cell, born and cancelled
with the membership, watches that cell's ``prog_version`` and ``classes``
and ships ``set_cell``, its contents alone. Two layout events,
``layout.set`` (the layout, one commit) and ``layout.transfer`` (two,
:func:`nuspace.web.ops.layout.transfer`); ``cell.create`` carries the layout
with its new cell in place.

**A pane with nothing to draw is told why.** A plane not in the space, or
removed, ships ``set_absent`` ``missing``, in the head's place.

**Statuses come from records, never stored.** A pane shows the plane run
nav keeps for it (``Pane.run``), so two tabs on one plane each see their
own. Per cell: its exec in that run, one point read. Live is running, an
exec not begun is starting while the run is live, an ended one reads by
its exit. Event, one arm per run: an exec's start or end names its cell,
and that one cell's status ships (``set_cell_status``); the run's end
reads every shown cell again, as does a new run. Output flushes are never
heard.

**The head and the trail follow the chain.** The trail is read here, not
off the sidebar, which ships only the branches a tab has open. One arm
follows the plane's chain to root
(:func:`~nuspace.utils.watch.follow_chain`: each hop's entry and parents)
and its own slots, so a rename, a removal or a move above wakes it, and a
write anywhere else does not. A plane removed from another tab turns its
pane absent, and a restore brings the head back. Level, no re-checks: a
missed notification leaves the display stale until the next change.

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
A Planes tree row's menu asks the sidebar for :func:`plane_facts`, the
same row with no pane and no run.

**A cell's classes are its node's.** Each shipped cell carries
``Node.classes``, what its install or its author gave it, and not its spec,
so the browser binds behaviour to a class and never to who made a cell.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nuspace
from nuspace.cell import Cell
from nuspace.ops.brackets import atomic
from nuspace.shapes import (
    EXIT_CANCELLED,
    EXIT_FAILED,
    EXIT_INTERRUPTED,
    EXIT_KILLED,
    EXIT_LOST,
    EXIT_REVOKED,
    Space,
)
from nuspace.shapes.node import ROOT
from nuspace.utils import keys_of
from nuspace.utils.fabrics import written
from nuspace.utils.tree import chain_of, entry, parent_of, parents
from nuspace.utils.watch import follow_chain
from nuspace.web import ops as web
from nuspace.web.ops import layout
from nuspace.web.ops.layout.model import LayoutSwapped
from nuspace.web.ops.specs import held, installed
from nuspace.web.shapes import CLASS, VIEWER_INSPECTOR, Conn, Web
from nuspace.web.ui.utils import Arms, field_dict, field_str, placed
from nuspace.web.ui.viewer import interactions
from nuspace.web.ui.viewer.interactions import (
    ABSENT_MISSING,
    STATE_FAILED,
    STATE_IDLE,
    STATE_RUNNING,
    STATE_STARTING,
    STATE_STOPPED,
)
from nuspace.web.ui.viewer.ref import pane_ref


if TYPE_CHECKING:
    from collections.abc import Callable

    from nustd.ui.core import Ref


__all__ = [
    "PROGRAM",
    "WEB_FLAGS",
    "cell_info",
    "cell_row",
    "chain_or_none",
    "members",
    "plane_facts",
    "plane_head",
    "plane_info",
    "status_of",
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


def _shown(plane: nu.StrArg) -> nu.List:
    """The ids of the cells a pane on ``plane`` shows, in order: its live cells, child planes left out.

    The one read of a pane's membership: what the order ships, which cells
    get an arm, which statuses are read. ``[]`` for a plane with no node.
    Cost: O(the plane's entries).
    """
    return nu.List(nuspace.plane.children(plane, exclude_planes=True))


# --- What the browser is handed: bare reads ----------------------------------


def members(plane: nu.StrArg) -> nu.List:
    """The cells a pane on ``plane`` shows, as ``{id, name}`` in order. Bare read.

    ``name`` is the cell's name in this plane: entry data, so it rides the
    order, never a cell's own row. Cost: O(the plane's entries).
    """

    def one(at: nu.Nu) -> nu.Dict:
        cid = nu.Str(at)
        return nu.Dict.of(id=cid, name=entry(plane, cid).name.fallback(""))

    return _shown(plane).iter().map(one).to_list()


def cell_row(cell: nu.StrArg) -> nu.Dict:
    """One cell as a pane draws it, ``{id, source, draws, classes}``. Bare read.

    ``draws`` is whether its prog draws (``"ui"`` among its fabrics).
    ``classes`` are its node's. Its name is its plane's to say
    (:func:`members`), its spec stays home: the browser binds to classes,
    never to a spec. Cost: O(1), three reads.
    """
    row = Space.nodes[cell]
    return nu.Dict.of(
        id=cell,
        source=nu.str(row.prog.fallback("")),
        draws=nu.List(row.fabrics.fallback([])).contains("ui"),
        classes=row.classes.fallback([]),
    )


def _pane_run(sid: nu.StrArg, pane: nu.StrArg) -> nu.Str:
    """The run nav keeps for the tab's pane, ``""`` for none."""
    return nu.Str(Conn.connections[sid].panes[pane].run.fallback(""))


def _spec_says(table: nu.StrArg, name: nu.StrArg) -> nu.Str:
    """What the listing's ``table`` (eg ``cell_labels``) says of spec ``name``, ``""`` for nothing. Bare read."""
    return nu.Str(nu.Dict(held().get_item(table, {})).get_item(name, ""))


def cell_info(sid: nu.StrArg, pane: nu.StrArg, plane: nu.StrArg, cell: nu.StrArg) -> nu.Dict:
    """What one cell is and how it last ran, as a ``cell.info`` is answered. Bare read.

    ``{cell_id, name, spec, label, icon, version, created_at, modified_at,
    run}``. ``name`` is its name in ``plane``. ``spec`` is the name of the
    spec it was made from, ``label`` and ``icon`` that spec's as the
    listing holds it (:mod:`nuspace.web.ops.specs`), ``""`` for none or one not
    installed. ``version`` counts its prog
    writes. Times are epoch seconds, ``0`` for never.

    ``run`` is its exec in the run the tab's pane follows, the one its
    status is read off: ``{id, version, by, created_at, started_at,
    ended_at, exit, error}``, ``id`` (the exec's latest attempt) of ``""``
    when it has none there; ``by`` is the run's. Cost: O(1), a few reads.
    """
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
        label=_spec_says("cell_labels", made),
        icon=_spec_says("cell_icons", made),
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


def plane_facts(plane: nu.StrArg, *, counted: bool = True) -> nu.Dict:
    """What a plane is, with no pane and no run: the part of :func:`plane_info` a tree row shows. Bare read.

    ``{plane_id, spec, label, cells, children, created_at, modified_at}``.
    ``spec`` is the name of the PlaneSpec it was made from, ``label`` that
    spec's as the listing holds it, ``""`` for none or one not installed.
    ``children`` counts the live planes inside it, off the child planes
    index. ``cells`` counts its live cells, a walk of its entries, so only
    an ask reads it: ``counted=False`` leaves the key out, for a feed
    whose browser counts the cells it holds. Times are epoch seconds, ``0``
    for never. Cost: O(child planes), plus O(the plane's entries) counted.
    """
    row = Space.nodes[plane]
    made = nu.Str(row.spec.fallback(""))
    facts = {
        "plane_id": plane,
        "spec": made,
        "label": _spec_says("plane_labels", made),
        "children": nu.List(nuspace.plane.child_planes(plane)).len(),
        "created_at": row.created_at.fallback(0.0),
        "modified_at": row.modified_at.fallback(0.0),
    }
    if counted:
        facts["cells"] = _shown(plane).len()
    return nu.Dict.of(**facts)


def plane_info(
    sid: nu.StrArg, pane: nu.StrArg, plane: nu.StrArg, *, counted: bool = True
) -> nu.Dict:
    """What the pane's plane is and how it runs in this pane, as a ``plane.info`` is answered. Bare read.

    :func:`plane_facts`, with ``prog`` (its prog's source), ``classes`` (its
    classes) and ``run``. The inspector shows it whole; the web viewer's
    ``...`` menu asks for it.

    ``run`` is the run the tab's pane follows, the one its cells' statuses
    are read off: ``{id, version, by, created_at, started_at, ended_at,
    exit, error}`` (``version`` the prog version it started with), ``id``
    of ``""`` for none (an inspector pane runs nothing). ``counted`` as
    :func:`plane_facts`'s. Cost: as :func:`plane_facts`'s.
    """
    row = Space.nodes[plane]
    run = _pane_run(sid, pane)
    pr = Space.runs[run]
    return plane_facts(plane, counted=counted).merge(
        nu.Dict.of(
            prog=nu.str(row.prog.fallback("")),
            classes=row.classes.fallback([]),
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
    )


def plane_head(plane: nu.StrArg) -> nu.Dict:
    """``{absent, title, icon, system, editable, width, viewer}`` for a pane on a plane. Bare read.

    ``absent`` says why the pane has nothing to draw, ``""`` when it has:
    :data:`ABSENT_MISSING` for no plane or a removed one. Every plane in
    the space has a view (no "on the web" flag): ``viewer`` says which
    draws it, ``web`` or ``inspector`` (:func:`nuspace.web.viewer_of`,
    picked by the plane's classes). ``title`` is its name (canonical entry),
    ``system`` whether remove refuses it, ``editable`` and ``width`` its
    view (:func:`nuspace.web.view`). Cost: O(depth + the plane's entries),
    a few reads.
    """
    row, flags = Space.nodes[plane], web.view(plane)
    there = nuspace.cell.exists(Cell.from_id(plane)).and_(row.kind == "plane")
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
        return kind.and_(editable).and_(nuspace.cell.exists(Cell.from_id(plane)))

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
    """The planes above ``plane``, top first, as ``{id, title, icon}``, set into ``into``. Bare term.

    Climbs each plane's one parent up to root, root left out: ``[]`` for a
    top level plane and for no plane. Never the sidebar's tree, which holds
    only the branches a tab has open. Cost: O(depth), a few reads a level.
    """
    at, crumbs = _Climb.at, _Climb.crumbs
    above = parent_of(at)
    crumb = nu.Dict.of(
        id=nu.Str(at),
        title=entry(above, at).name.fallback(""),
        icon=Space.nodes[at].icon.fallback(""),
    )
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


def status_of(run: nu.StrArg, cell: nu.StrArg) -> nu.Dict:
    """One cell's status in one run, ``{cell_id, state, error, at}``. Bare read.

    Its exec in the run (``Space.execs[run].cells[cell]``, the newest
    attempt), one point read: never a walk of the run's execs. Live is
    running. Ended, it reads by its exit (:data:`_ENDED`, else idle), failed
    with its error. No exec yet: starting while the run is live (the prog
    has not reached it), idle once the run is over. A ``run`` of ``""`` is
    idle. ``at`` is the newest stamp the read rests on (the exec's start or
    end, the run's end), so a read never replaces a newer one. Cost: O(1), a
    few reads.
    """
    sheet = Space.execs[run]
    ex = sheet.cells[cell]
    row = Space.runs[run]
    there = nu.Bool(nu.If(nu.Str(run) == "", False, Space.runs.contains(run)))
    going = nu.Bool(nu.If(there, row.ended_at.exists().not_(), False))
    live = nu.Bool(nu.If(sheet.live.exists(), sheet.live.contains(cell), False))
    ended = nu.Str(nu.Switch(ex.exit.fallback(""), _ENDED, default=STATE_IDLE))
    none = nu.If(going, STATE_STARTING, STATE_IDLE)
    said = nu.Str(nu.If(live, STATE_RUNNING, nu.If(ex.started_at.exists(), ended, none)))
    stamps = nu.List.of(
        ex.started_at.fallback(0.0), ex.ended_at.fallback(0.0), row.ended_at.fallback(0.0)
    )
    return nu.Dict(
        nu.If(
            there,
            nu.Dict.of(
                cell_id=cell,
                state=said,
                error=nu.If(said == STATE_FAILED, ex.error.fallback(""), ""),
                at=nu.Max(nu.Iter(stamps)),
            ),
            nu.Dict.of(cell_id=cell, state=STATE_IDLE, error="", at=0.0),
        )
    )


# --- Shipping ------------------------------------------------------------------


def chain_or_none(plane: nu.StrArg) -> nu.List:
    """The canonical chain of ids from root to ``plane``, ``[]`` while it is not in the space. A read.

    What a pane follows: a plane that lands after its pane opened has no
    chain yet, and its pane waits on its ``kind`` (written by its add).
    """
    there = Space.nodes.contains(plane).and_(parents(plane).exists())
    return nu.List(nu.If(there, chain_of(plane), nu.Literal([])))


def _chain(arms: Arms, pane: Ref, plane: nu.Str) -> nu.Nu:
    """The pane's head and trail, shipped again when its chain to root or its own slots change.

    One chain watch (:func:`~nuspace.utils.watch.follow_chain`): each hop's
    entry (a name, a removal, a restore, a transfer out) and each hop's
    parents, re-subscribed when the chain moves. Beside it, the plane's own
    ``icon``, ``classes`` (the viewer), ``kind`` (the plane landing after its
    pane opened), its view flags, and the icons of the planes above (the
    trail's crumbs). A sibling's write, a reorder, a cell's write, a write
    anywhere else wake nothing. Each of the head and the trail ships only
    when it differs from what it shipped last: a rename above reships the
    trail alone, a flag the head alone. Cost a wake: O(depth).
    """
    row = Space.nodes[plane]
    also = nu.OnAny(
        row.icon.on_change(),
        row.classes.on_change(),
        row.kind.on_change(),
        *(getattr(Web.views[plane], flag).on_change() for flag in WEB_FLAGS),
        nu.OnAnyEach(chain_or_none(plane), lambda n: Space.nodes[nu.Str(n)].icon.on_change()),
    )

    def show(got: nu.Dict) -> nu.Nu:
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

    def passes(head: nu.ObjectRef, crumbs: nu.ObjectRef) -> nu.Nu:
        def read(now_head: nu.ObjectRef, now_crumbs: nu.ObjectRef) -> nu.Nu:
            got = atomic(now_head.set(plane_head(plane)) >> trail(plane, into=now_crumbs))
            new_head = nu.Object(now_head) != nu.Object(head)
            new_crumbs = nu.Object(now_crumbs) != nu.Object(crumbs)
            heads = nu.IfDo(new_head, show(nu.Dict(now_head)) >> head.set(nu.Object(now_head)))
            trails = nu.IfDo(
                new_crumbs,
                interactions.set_trail(pane, nu.List(now_crumbs))
                >> crumbs.set(nu.Object(now_crumbs)),
            )
            return got >> heads >> trails

        body = arms.guard(nu.let(read, now_head=None, now_crumbs=None), "head")
        return follow_chain(chain_or_none(plane), body, also=also)

    return arms.kept(nu.let(passes, head=None, crumbs=None), "head")


def _order(arms: Arms, pane: Ref, plane: nu.Str) -> nu.Nu:
    """The pane's membership and its layout, one commit, shipped again when either changes.

    The plane's ``Children.modified_at`` moves on every write to its
    entries (a cell added, removed, restored, moved, renamed, linked or
    transferred); the layout on its own writes. The layout is
    :func:`nuspace.web.ops.layout.get`'s, which may heal the slot: its write
    wakes this once more, and that pass ships nothing. Distinct: a stamp
    that changes nothing shown (a child plane's write, a move in place)
    costs the read and no frame. Never a cell's contents: each cell has its arm.
    """

    def read(into: nu.ObjectRef) -> nu.Nu:
        def got(areas: nu.ObjectRef) -> nu.Nu:
            held = nu.Dict.of(cells=members(plane), layout=nu.Dict(areas))
            return layout.get(plane, into=areas) >> into.set(held)

        return atomic(nu.let(got, areas={}))

    def send(held: nu.Object) -> nu.Nu:
        got = nu.Dict(held)
        return interactions.set_order(pane, nu.List(got["cells"]), nu.Dict(got["layout"]))

    changes = [
        atomic(Space.entries[plane].modified_at.on_change()),
        atomic(Web.views[plane].layout.on_change()),
    ]
    return arms.distinct("order", changes, read, send)


def _cell(arms: Arms, pane: Ref, cell: nu.Str) -> nu.Nu:
    """One shown cell's contents, shipped when its arm is born and on every write to its prog or classes.

    ``fabrics`` is not watched: only the add and a prog write set it, in the
    commit that moves ``prog_version``.
    """
    row = Space.nodes[cell]
    ship = nu.let(
        lambda held: interactions.set_cell(pane, nu.Dict(held)), held=atomic(cell_row(cell))
    )
    changes = [atomic(row.prog_version.on_change()), atomic(row.classes.on_change())]
    return arms.states("cell", changes, ship)


def _cells(arms: Arms, pane: Ref, plane: nu.Str) -> nu.Nu:
    """One arm per shown cell, born and cancelled as the plane's membership moves. Never ends."""
    shown = atomic(_shown(plane))
    changed = atomic(Space.entries[plane].modified_at.on_change())
    each = nu.ReconcileLatestEach(shown, changed, lambda at: _cell(arms, pane, nu.Str(at)))
    return arms.kept(each, "cells")


class _Said(nu.Shape):
    """What a pane's status arm shipped last, per cell: ``{cell: {state, error, at}}``."""

    last = nu.ObjectRef.slot()


def _status(arms: Arms, pane: Ref, sid: nu.StrArg, pane_id: nu.Str, plane: nu.Str) -> nu.Nu:
    """The statuses, following the pane's run: every shown cell's once, then each as its exec moves.

    Event, one arm per run: an exec's start or end names the cell it moved,
    so a transition reads and ships that one cell. The run's end moves every
    cell and names none: all are read again. On a run (the pane opening, a
    restart) every shown cell is read once, right after the subscriptions
    bind and again a moment later, which covers a start landing while they
    bind. A read ships only what differs from the last one shipped for its
    cell, and never one older than it (``at``), so the passes may land in
    any order. Output flushes are never heard. No run yet reads ``""``:
    every cell idle, so a pane nav has not brought up (an inspector pane,
    which never gets one) is still answered.
    """

    def ship(read: nu.Dict) -> nu.Nu:
        cell = nu.Str(read["cell_id"])
        last = nu.Dict(_Said.last)
        was = nu.Dict(last.get_item(cell, nu.Dict.of(state="", error="", at=-1.0)))
        newer = nu.Float(read["at"]) >= nu.Float(was["at"])
        moved = (nu.Str(read["state"]) != nu.Str(was["state"])).or_(
            nu.Str(read["error"]) != nu.Str(was["error"])
        )
        now = nu.Dict.of(state=read["state"], error=read["error"], at=read["at"])
        keep = _Said.last.set(last.merge(nu.dict(nu.List.of(nu.List.of(cell, now)))))
        said = nu.Dict.of(cell_id=cell, state=read["state"], error=read["error"])
        return nu.IfDo(newer.and_(moved), keep >> interactions.set_cell_status(pane, said))

    def one(run: nu.Str, cell: nu.Str) -> nu.Nu:
        return nu.let(lambda held: ship(nu.Dict(held)), held=atomic(status_of(run, cell)))

    def watch(at: nu.Nu) -> nu.Nu:
        run = nu.Str(at)
        every = nu.let(
            lambda held: nu.ForEachDo(nu.List(held), lambda c: one(run, nu.Str(c))),
            held=atomic(_shown(plane)),
        )

        def on_exec(key: nu.Nu) -> nu.Nu:
            # ``(..., "cells", <exec key>, "started_at")``. The exec key of a cell of the plane
            # itself is its id; one under a child plane is no cell this pane shows.
            cell = nu.Str(nu.List(key)[-2])
            listed = Space.entries[plane].children
            live = entry(plane, cell).removed_at.exists().not_()
            ours = nu.Bool(nu.If(listed.contains(cell), live, False))
            return nu.IfDo(atomic(ours), one(run, cell))

        cells = Space.execs[run].cells
        execs = nu.OnAny(
            cells.on_descendants_change("*", "started_at"),
            cells.on_descendants_change("*", "ended_at"),
        )
        reacted = arms.kept(nu.ReactEach(atomic(execs), on_exec), "status")
        ended = atomic(Space.runs[run].ended_at.on_change())
        swept = arms.kept(
            nu.Reconcile(ended, arms.guard(every, "statuses"), after=(0.3,)), "statuses"
        )
        live = nu.IfDo(run == "", every, nu.ParallelAsync(reacted, swept))
        return nu.let(_Said, live, last=nu.Dict.create())

    run_of = Conn.connections[sid].panes[pane_id].run
    followed = nu.ReconcileLatest(atomic(run_of.fallback("")), atomic(run_of.on_change()), watch)
    return arms.kept(followed, "status")


def _inspected(
    arms: Arms,
    pane: Ref,
    sid: nu.StrArg,
    pane_id: nu.Str,
    plane: nu.Str,
) -> nu.Nu:
    """The inspector's data: the plane's info, pushed while the inspector draws the pane.

    The inspector is read-only and asks nothing, so its pane is handed
    :func:`plane_info` (the plane's info and prog; its cells ride
    ``set_order`` and ``set_cell``) on open and again when its prog, its
    classes or its entries change. With no cell count: the browser counts
    the cells the pane holds, and a count here would walk the plane on
    every wake. Its node's ``modified_at`` is shown, never watched. A
    web-viewer pane gets nothing here: its ``...`` menu asks. Follows the
    viewer as it changes (the plane given or losing ``web``).
    """
    row = Space.nodes[plane]

    def kind(at: nu.Nu) -> nu.Nu:
        inspected = nu.Str(at) == VIEWER_INSPECTOR
        info = plane_info(sid, pane_id, plane, counted=False)
        ship = nu.let(
            lambda held: interactions.set_plane_info(pane, nu.Dict(held)), held=atomic(info)
        )
        changes = [
            atomic(row.prog_version.on_change()),
            atomic(row.classes.on_change()),
            atomic(Space.entries[plane].modified_at.on_change()),
        ]
        return nu.IfDo(inspected, arms.states("inspected", changes, ship))

    viewer = nu.If(nuspace.cell.exists(Cell.from_id(plane)), web.viewer_of(plane), "")
    changed = row.classes.on_change()
    return arms.kept(nu.ReconcileLatest(atomic(viewer), atomic(changed), kind), "inspected")


# --- Events ----------------------------------------------------------------------


def _create(arms: Arms, sid: nu.StrArg, plane: nu.Str, event: nu.Nu) -> nu.Nu:
    """A cell from the installed CellSpec ``name`` names, or the starter program for an empty one, then its layout.

    A spec's cell is its install's: its source, name and classes, ``web``
    among them when it draws. The spec is found and its install built only
    when the create runs (:func:`~nuspace.web.ops.specs.installed`); a name
    nothing installed has raises ``Missing``. The starter cell gets ``web`` here, so the
    ``.web`` selector wraps it when a pane runs it.

    The browser sends a throwaway ``token``, never an id, and its ``layout``
    holds the token where the new cell sits, in any area. The cell lands
    first (its own commits), then the layout is set, the token read as the id
    it got (another commit), then the tab is told what was made
    (:meth:`~nuspace.web.ui.utils.Arms.created`). The pane's live run starts
    it through its prog's reconcile. ``layout`` is read before anything is
    written, so a malformed event writes nothing.
    """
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
                    skip_validation=True,
                )
            )

        install = installed("cells", name, parent=plane, id_into=id_into, name_into=name_into)
        return nu.IfDo(
            name == "",
            nu.let(
                starter,
                # Builtin: built for its fabrics only, never validated.
                fabrics=written(PROGRAM, scope={"plane": plane, "cell": ""}, skip_validation=True),
            ),
            install,
        )

    def placed_in(areas: nu.ObjectRef) -> nu.Nu:
        def laid(cell: nu.Str) -> nu.Nu:
            swapped = nu.Dict(LayoutSwapped(nu.Dict(areas), token, cell))
            return atomic(layout.set(plane, swapped))

        return arms.created(sid, token, made, laid)

    return nu.let(placed_in, areas=field_dict(event, "layout"))


def _update(cell: nu.Str, event: nu.Nu) -> nu.Nu:
    """A cell's prog replaced, built and validated first, outside the commit.

    A source that does not build or validate is saved all the same (the
    tab saves on every keystroke), with no fabric.

    The pane's live run restarts it through its prog's reconcile.
    """
    source = field_str(event, "source")

    def on(held: nu.ObjectRef) -> nu.Nu:
        plane = nu.Str(held)

        def write(fabrics: nu.ObjectRef) -> nu.Nu:
            return atomic(
                nuspace.cell.set_prog(
                    cell, source, fabrics=nu.Object(fabrics), skip_validation=True
                )
            )

        return nu.let(write, fabrics=written(source, scope={"plane": plane, "cell": cell}))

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


def _transfer(cell: Cell, plane: nu.StrArg, areas: nu.DictArg) -> nu.Nu:
    """A cell dropped on another plane: ``cell.transfer``, then that plane's layout. Two commits.

    Space then Web: a view write that fails leaves the cell transferred,
    and the target's next ``layout.get`` puts it last in body. The old plane
    heals on its own next get.
    """
    return atomic(nuspace.cell.transfer(cell, plane)) >> atomic(web.set_view(plane, layout=areas))


def _layout_events(arms: Arms, pane: Ref, plane: nu.Str) -> list[nu.Nu]:
    """Browser to store: the pane's two layout events, each carrying a whole layout, every area.

    ``layout.set`` (every reorder, strip, column, resize and move between
    areas on the plane, one commit) and ``layout.transfer`` (a cell to
    another plane by ``cell.transfer``, then that plane's layout by ``web.set_view``, two
    commits, Space then Web). Each arm's term is a few nodes: every arm is
    compiled with the tab's term when web starts.
    """
    return [
        arms.event(
            "layout_set",
            interactions.on_set_layout(pane),
            lambda ev: atomic(layout.set(plane, field_dict(ev, "layout"))),
        ),
        arms.event(
            "layout_transfer",
            interactions.on_transfer_layout(pane),
            # The layout read first: a malformed event transfers nothing.
            lambda ev: nu.let(
                lambda areas: _transfer(
                    Cell.from_entry(plane, field_str(ev, "cell_id")),
                    field_str(ev, "plane_id"),
                    nu.Dict(areas),
                ),
                areas=field_dict(ev, "layout"),
            ),
        ),
    ]


def _events(
    arms: Arms,
    pane: Ref,
    sid: nu.StrArg,
    pane_id: nu.Str,
    plane: nu.Str,
) -> list[nu.Nu]:
    """Browser to store: one arm per pane op. A restart is this pane's, not another's."""

    def on_cell(name: str, change: nu.Nu, op: Callable[[nu.Str, nu.Nu], nu.Nu]) -> nu.Nu:
        return arms.event(name, change, lambda ev: op(field_str(ev, "cell_id"), ev))

    return [
        arms.event(
            "rename",
            interactions.on_rename_plane(pane),
            lambda ev: atomic(nuspace.cell.rename(Cell.from_id(plane), field_str(ev, "title"))),
        ),
        arms.event(
            "icon",
            interactions.on_set_icon(pane),
            lambda ev: atomic(nuspace.cell.set_icon(plane, field_str(ev, "icon"))),
        ),
        arms.event(
            "delete",
            interactions.on_delete_plane(pane),
            lambda _: atomic(nuspace.cell.remove(Cell.from_id(plane))),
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
            lambda ev: _create(arms, sid, plane, ev),
        ),
        on_cell("update", interactions.on_update_cell(pane), lambda c, ev: _update(c, ev)),
        on_cell(
            "delete_cell",
            interactions.on_delete_cell(pane),
            lambda c, _: atomic(nuspace.cell.remove(Cell.from_entry(plane, c))),
        ),
        on_cell(
            "move",
            interactions.on_move_cell(pane),
            lambda c, ev: placed(
                ev, lambda **at: atomic(nuspace.cell.move(Cell.from_entry(plane, c), **at))
            ),
        ),
        arms.event(
            "plane_info",
            interactions.on_plane_info(pane),
            lambda _: nu.let(
                lambda held: interactions.set_plane_info(pane, nu.Dict(held)),
                held=atomic(plane_info(sid, pane_id, plane)),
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
                held=atomic(cell_info(sid, pane_id, plane, c)),
            ),
        ),
        on_cell(
            "transfer",
            interactions.on_transfer_cell(pane),
            lambda c, ev: placed(
                ev,
                lambda **at: atomic(
                    nuspace.cell.transfer(
                        Cell.from_entry(plane, c), field_str(ev, "plane_id"), **at
                    )
                ),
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
) -> nu.Nu:
    """One open pane, live: its watches and its events, on its own node. Never ends.

    Cancelled when the pane closes, and on its way out it erases its node,
    whatever it drew with it. An erase that cannot reach the tab (it closed,
    which is what cancelled the arm) has nothing left to clean.
    """
    pane = pane_ref(viewer, pane_id)
    live = nu.ParallelAsync(
        _chain(arms, pane, plane),
        _order(arms, pane, plane),
        _cells(arms, pane, plane),
        _status(arms, pane, sid, pane_id, plane),
        _inspected(arms, pane, sid, pane_id, plane),
        *_events(arms, pane, sid, pane_id, plane),
        *_layout_events(arms, pane, plane),
    )
    erased = nu.TryCatch(pane.erase(), catch=lambda _: nu.Noop())
    return nu.TryCatch(live, finally_=erased)


def viewer_feed(viewer: Ref, sid: nu.StrArg, toasts: Ref) -> nu.Nu:
    """The viewer of one tab, live, as one term. Never ends.

    What a cell's or a plane's info names its spec by is read off the
    listing the store holds when it is asked (:mod:`nuspace.web.ops.specs`).

    Args:
        viewer: The shell's viewer ref, the panes' parent.
        sid: The tab, whose row must exist before this runs.
        toasts: The tab's toast ref, where a failed event shows.
    """
    arms = Arms("pane", toasts)
    tab = Conn.connections[sid]

    def opening(at: nu.Nu) -> nu.Str:
        pane = nu.Str(at)
        return pane + _OPEN + nu.Str(tab.panes[pane].opened.fallback(""))

    def arm(at: nu.Nu) -> nu.Nu:
        pane = nu.Str(nu.Str(at).partition(_OPEN)[0])
        # The pane's plane is fixed for its open: read once. None read: the pane
        # closed as its arm started (its tab went), and there is nothing to draw.
        return nu.let(
            lambda held: nu.IfDo(nu.Str(held) != "", _pane(arms, viewer, sid, pane, nu.Str(held))),
            held=atomic(tab.panes[pane].plane.fallback("")),
        )

    listed = nu.If(
        tab.order.exists(), nu.list(tab.order).iter().map(opening).to_list(), nu.Literal([])
    )
    changed = nu.OnAny(tab.order.on_change(), tab.panes.on_descendants_change("*", "opened"))
    panes = nu.ReconcileLatestEach(atomic(listed), atomic(changed), arm)
    viewing = Arms("viewer", toasts)
    return nu.ParallelAsync(viewing.kept(panes, "panes"), _resolving(viewing, viewer))


def _resolving(arms: Arms, viewer: Ref) -> nu.Nu:
    """Browser asks: a ``/c/`` URL to the id it names, answered on the viewer (:func:`nuspace.web.resolve`)."""

    def answer(ev: nu.Nu) -> nu.Nu:
        url = field_str(ev, "url")
        return nu.let(
            lambda held: interactions.set_resolved(viewer, url, nu.Str(held)),
            held=atomic(web.resolve(url)),
        )

    return arms.event("resolve", interactions.on_resolve(viewer), answer)
