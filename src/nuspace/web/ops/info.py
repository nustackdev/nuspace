"""What the web device reads off the space to hand a tab: node rows, infos, statuses, trails.

Bare reads, the caller brackets them. None reads a plane's membership but
:func:`explorer_info` (the explorer lists cells because the plane does not
draw itself) and the counts a ``plane.info`` ask makes. Everything a tab
shows of a node goes through :func:`node_row`, so a slot header, a
CellFrame and a sidebar row name a node the same way.

Safe for a worker to import: it pulls in no server.
"""

from __future__ import annotations

import nu
import nuspace
from nuspace.cell import Cell
from nuspace.errors import Missing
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
from nuspace.utils.tree import chain_of, entry, parent_of, parents

from ..refs.space import (
    ROOT_ID,
    STATE_FAILED,
    STATE_IDLE,
    STATE_RUNNING,
    STATE_STARTING,
    STATE_STOPPED,
)
from ..shapes import CLASS, Conn
from .specs import held


__all__ = [
    "cell_info",
    "chain_or_none",
    "explorer_info",
    "info",
    "node_row",
    "plane_facts",
    "plane_info",
    "slot_run",
    "status_of",
    "store_id",
    "targets",
    "trail",
    "wire_id",
]


def wire_id(node: nu.StrArg) -> nu.Str:
    """A store id as the browser names it: root is :data:`~nuspace.web.refs.space.ROOT_ID`."""
    return nu.Str(nu.If(nu.Str(node) == ROOT, ROOT_ID, node))


def store_id(node: nu.StrArg) -> nu.Str:
    """A browser id as the store names it: :data:`~nuspace.web.refs.space.ROOT_ID` is root."""
    return nu.Str(nu.Switch(node, {ROOT_ID: ROOT}, default=node))


def node_row(node: nu.StrArg, parent: nu.StrArg, *, framed: bool = False) -> nu.Dict:
    """One node as the space store holds it, reached through ``parent``. Bare read.

    ``{id, kind, name, title, icon, classes, system, parent, spec}``:
    ``name`` and ``title`` are its entry's name in ``parent``, ``parent`` the
    browser's id for it. ``framed`` adds what a CellFrame draws: ``source``
    and ``draws`` (whether its prog draws, ``"ui"`` among its fabrics). Cost:
    O(1), a few reads.
    """
    row = Space.nodes[node]
    name = entry(parent, node).name.fallback("")
    fields = {
        "id": node,
        "kind": row.kind.fallback(""),
        "name": name,
        "title": name,
        "icon": row.icon.fallback(""),
        "classes": row.classes.fallback([]),
        "system": row.system.fallback(False),
        "parent": wire_id(parent),
        "spec": row.spec.fallback(""),
    }
    if framed:
        fields["source"] = nu.str(row.prog.fallback(""))
        fields["draws"] = nu.List(row.fabrics.fallback([])).contains("ui")
    return nu.Dict.of(**fields)


def slot_run(sid: nu.StrArg, slot: nu.StrArg) -> nu.Str:
    """The run nav keeps for the tab's slot, ``""`` for none."""
    return nu.Str(Conn.connections[sid].slots[slot].run.fallback(""))


def _spec_says(table: nu.StrArg, name: nu.StrArg) -> nu.Str:
    """What the listing's ``table`` (eg ``cell_labels``) says of spec ``name``, ``""`` for nothing."""
    return nu.Str(nu.Dict(held().get_item(table, {})).get_item(name, ""))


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


def cell_info(sid: nu.StrArg, slot: nu.StrArg, plane: nu.StrArg, cell: nu.StrArg) -> nu.Dict:
    """What one cell is and how it last ran, as an ``info`` ask on a cell is answered. Bare read.

    ``{cell_id, name, spec, label, icon, version, created_at, modified_at,
    run}``. ``name`` is its name in ``plane``. ``spec`` is the name of the
    spec it was made from, ``label`` and ``icon`` that spec's as the
    listing holds it (:mod:`nuspace.web.ops.specs`), ``""`` for none or one
    not installed. ``version`` counts its prog writes. Times are epoch
    seconds, ``0`` for never.

    ``run`` is its exec in the run the tab's slot follows, the one its
    status is read off: ``{id, version, by, created_at, started_at,
    ended_at, exit, error}``, ``id`` (the exec's latest attempt) of ``""``
    when it has none there or no slot was given; ``by`` is the run's.
    Cost: O(1), a few reads.
    """
    row = Space.nodes[cell]
    made = nu.Str(row.spec.fallback(""))
    run = slot_run(sid, slot)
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


def plane_facts(plane: nu.StrArg, *, counted: bool = True) -> nu.Dict:
    """What a plane is, with no slot and no run: the part of :func:`plane_info` a tree row shows. Bare read.

    ``{plane_id, spec, label, cells, children, created_at, modified_at}``.
    ``spec`` is the name of the PlaneSpec it was made from, ``label`` that
    spec's as the listing holds it, ``""`` for none or one not installed.
    ``children`` counts the live planes inside it, off the child planes
    index. ``cells`` counts its live cells, a walk of its entries, so only
    an ask reads it: ``counted=False`` leaves the key out. Times are epoch
    seconds, ``0`` for never. Cost: O(child planes), plus O(the plane's
    entries) counted.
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
        facts["cells"] = nu.List(nuspace.plane.children(plane, exclude_planes=True)).len()
    return nu.Dict.of(**facts)


def plane_info(
    sid: nu.StrArg, slot: nu.StrArg, plane: nu.StrArg, *, counted: bool = True
) -> nu.Dict:
    """What a slot's plane is and how it runs in that slot, as an ``info`` ask with a slot is answered. Bare read.

    :func:`plane_facts`, with ``prog`` (its prog's source), ``classes`` (its
    classes) and ``run``: the run the tab's slot follows, ``{id, version,
    by, created_at, started_at, ended_at, exit, error}`` (``version`` the
    prog version it started with), ``id`` of ``""`` for none (an explorer
    slot runs nothing). Cost: as :func:`plane_facts`'s.
    """
    row = Space.nodes[plane]
    run = slot_run(sid, slot)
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


def explorer_info(sid: nu.StrArg, slot: nu.StrArg, plane: nu.StrArg) -> nu.Dict:
    """What the explorer shows of a plane: :func:`plane_info` with no count, and its cells. Bare read.

    ``cells`` is each live cell ``{id, name, classes, source}`` in order. The
    one membership read in the device: a plane that does not draw itself
    has nobody else to list its cells. Cost: O(the plane's entries).
    """

    def card(at: nu.Nu) -> nu.Dict:
        cell = nu.Str(at)
        row = Space.nodes[cell]
        return nu.Dict.of(
            id=cell,
            name=entry(plane, cell).name.fallback(""),
            classes=row.classes.fallback([]),
            source=nu.str(row.prog.fallback("")),
        )

    cells = nu.List(nuspace.plane.children(plane, exclude_planes=True))
    listed = cells.iter().map(card).to_list()
    return plane_info(sid, slot, plane, counted=False).merge(nu.Dict.of(cells=listed))


def info(sid: nu.StrArg, slot: nu.StrArg, node: nu.StrArg, parent: nu.StrArg) -> nu.Dict:
    """The answer to an ``info`` ask: a plane's or a cell's, its run in ``slot`` when one is given. Bare read.

    A plane asked with a slot gets :func:`plane_info`, with none
    :func:`plane_facts` (a tree row's menu). A cell gets :func:`cell_info`,
    named in ``parent`` (``""``: its canonical parent). ``parent`` and
    ``slot`` may be ``""``.

    Raises:
        Missing: No node with that id.
    """
    within = nu.Str(nu.If(nu.Str(parent) == "", parent_of(node), store_id(parent)))
    kind = Space.nodes[node].kind.fallback("")
    plane = nu.If(nu.Str(slot) == "", plane_facts(node), plane_info(sid, slot, node))
    answered = nu.If(kind == "plane", plane, cell_info(sid, slot, within, node))
    return nu.Dict(
        nu.Require(Space.nodes.contains(node), answered, nu.Str("no node ") + node, exc_cls=Missing)
    )


def targets() -> nu.List:
    """Every plane a cell can be transferred to, as ``{id, title, icon}``, oldest first. Bare read.

    A live plane of class ``web`` (it draws itself) that is not a system
    plane: what Move to and a tree drop offer. The browser leaves the
    cell's own plane out. Cost: O(planes ever added), a few reads each.
    """

    def target(at: nu.Nu) -> nu.Bool:
        plane = nu.Str(at)
        row = Space.nodes[plane]
        system = nu.Bool(row.system.fallback(False))
        drawn = nu.List(row.classes.fallback([])).contains(CLASS)
        return drawn.and_(system.not_()).and_(nuspace.cell.exists(Cell.from_id(plane)))

    def look(at: nu.Nu) -> nu.Dict:
        plane = nu.Str(at)
        title = entry(parent_of(plane), plane).name.fallback("")
        return nu.Dict.of(id=plane, title=title, icon=Space.nodes[plane].icon.fallback(""))

    planes = keys_of(Space.indexes.planes)
    return nu.List(planes).iter().filter(target).map(look).to_list()


def chain_or_none(plane: nu.StrArg) -> nu.List:
    """The canonical chain of ids from root to ``plane``, ``[]`` while it is not in the space. A read.

    What a slot follows: a plane that lands after its slot opened has no
    chain yet, and its slot waits on its ``kind`` (written by its add).
    """
    there = Space.nodes.contains(plane).and_(parents(plane).exists())
    return nu.List(nu.If(there, chain_of(plane), nu.Literal([])))


def trail(plane: nu.StrArg) -> nu.List:
    """The planes above ``plane``, top first, by id: root left out. ``[]`` for top level or no plane. A read.

    Never the sidebar's tree, which holds only the branches a tab has open.
    Cost: O(depth).
    """
    chain = chain_or_none(plane)
    return nu.List(nu.If(chain.len() > 2, chain[1:-1], nu.Literal([])))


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
    """One cell's status in one run, ``{id, state, error, at}``. Bare read.

    Its exec in the run (``Space.execs[run].cells[cell]``, the newest
    attempt), one point read: never a walk of the run's execs. Live is
    running. Ended, it reads by its exit (:data:`_ENDED`, else idle), failed
    with its error. No exec yet: starting while the run is live (the prog
    has not reached it), idle once the run is over. A ``run`` of ``""`` is
    idle. ``at`` is the newest stamp the read rests on (the exec's start or
    end, the run's end), so a read never replaces a newer one. Cost: O(1), a
    few reads.

    Run knowledge, not plane knowledge: a cell's exec is keyed by its id
    when its plane's prog runs it directly. A prog that runs it under
    another key shows it idle.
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
                id=cell,
                state=said,
                error=nu.If(said == STATE_FAILED, ex.error.fallback(""), ""),
                at=nu.Max(nu.Iter(stamps)),
            ),
            nu.Dict.of(id=cell, state=STATE_IDLE, error="", at=0.0),
        )
    )
