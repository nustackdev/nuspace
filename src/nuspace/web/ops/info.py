"""What the web device reads off the space to hand a tab: store rows, infos, statuses, trails.

Bare reads, the caller brackets them. None reads a plane's membership:
counts are the ones the core ops keep, a page of targets is a window of the
planes index. Every row the tab's store holds is read here, one reader per
table (:data:`~nuspace.web.refs.space.TABLES`): :func:`node_row`,
:func:`source_row`, :func:`entry_row`, :func:`run_row`. Each reads ``None``
for a key whose thing is gone, so every surface names a node, an entry or a
run the same way.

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
from nuspace.shapes.run import KEY_SEP
from nuspace.utils.tree import chain_of, entry, parent_of, parents, path_of, stamped, stamped_above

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
    "TARGETS_PAGE",
    "cell_info",
    "chain_or_none",
    "entry_at",
    "entry_chain",
    "entry_row",
    "info",
    "node_row",
    "permalink",
    "plane_facts",
    "plane_info",
    "run_at",
    "run_row",
    "slot_run",
    "source_row",
    "status_of",
    "store_id",
    "targets",
    "trail",
    "wire_id",
]


#: How many planes one ``targets`` ask reads.
TARGETS_PAGE = 50


def wire_id(node: nu.StrArg) -> nu.Str:
    """A store id as the browser names it: root is :data:`~nuspace.web.refs.space.ROOT_ID`."""
    return nu.Str(nu.If(nu.Str(node) == ROOT, ROOT_ID, node))


def store_id(node: nu.StrArg) -> nu.Str:
    """A browser id as the store names it: :data:`~nuspace.web.refs.space.ROOT_ID` is root."""
    return nu.Str(nu.Switch(node, {ROOT_ID: ROOT}, default=node))


def node_row(node: nu.StrArg) -> nu.Dict:
    """One node's row of the ``nodes`` table, ``None`` for no node by that id. Bare read.

    ``{id, kind, classes, icon, spec, system, draws}``: the node itself,
    wherever it sits. ``draws`` is whether its prog draws (``"ui"`` among
    its fabrics). Its names are its entries' (:func:`entry_row`), its
    source a row of its own (:func:`source_row`). Cost: O(1), a few reads.
    """
    row = Space.nodes[node]
    fields = nu.Dict.of(
        id=node,
        kind=row.kind.fallback(""),
        classes=row.classes.fallback([]),
        icon=row.icon.fallback(""),
        spec=row.spec.fallback(""),
        system=row.system.fallback(False),
        draws=nu.List(row.fabrics.fallback([])).contains("ui"),
    )
    return nu.Dict(nu.If(Space.nodes.contains(node), fields, None))


def source_row(node: nu.StrArg) -> nu.Dict:
    """One node's row of the ``sources`` table, ``{id, source}``, ``None`` for no node by that id. Bare read."""
    source = nu.Dict.of(id=node, source=nu.str(Space.nodes[node].prog.fallback("")))
    return nu.Dict(nu.If(Space.nodes.contains(node), source, None))


def permalink(chain: nu.ListArg) -> nu.Str:
    """The entry a chain of ids ends on, as the store keys it: ``/@<plane>``, or ``/@<parent>/@<cell>`` for a leaf.

    Planes form a tree, so a plane's key is its id alone. A leaf cell may
    sit in several planes, so its key names the one it sits in, by the id
    the browser calls it (:func:`wire_id`). Cost: O(1), one read.
    """
    ids = nu.List(chain)
    node = nu.Str(ids[-1])
    plane = Space.nodes[node].kind.fallback("") == "plane"
    alone = plane.or_(ids.len() < 2)
    return nu.Str(nu.If(alone, nu.Str("/@") + node, nu.Str("/@") + wire_id(ids[-2]) + "/@" + node))


def entry_at(key: nu.StrArg) -> nu.List:
    """What a permalink names, ``[parent, node]`` by store ids, ``[]`` for a malformed one. A read.

    ``/@<plane>`` is the plane through its one parent, ``/@<parent>/@<cell>``
    the cell through ``parent`` (:data:`~nuspace.web.refs.space.ROOT_ID` for
    the top level). Cost: O(links) for a plane's, nothing for a leaf's.
    """
    parts = nu.List(nu.Str(key).split("/@"))
    leaf = parts.len() == 3
    well = (nu.Str(parts[0]) == "").and_(leaf.or_(parts.len() == 2))
    node = nu.Str(parts[-1])
    parent = nu.If(leaf, store_id(nu.Str(parts[1])), parent_of(node))
    return nu.List(nu.If(well.and_(node != ""), nu.List.of(parent, node), nu.Literal([])))


def entry_chain(parent: nu.StrArg, node: nu.StrArg) -> nu.List:
    """The chain of ids from root to ``node`` reached through plane ``parent``, ``[]`` while ``parent`` is not in the space. A read.

    Cost: O(depth).
    """
    above = nu.List(nu.If(nu.Str(parent) == ROOT, nu.List.of(ROOT), chain_or_none(parent)))
    return nu.List(nu.If(above.len() > 0, above + nu.List.of(node), nu.Literal([])))


def entry_row(key: nu.StrArg) -> nu.Dict:
    """One entry's row of the ``entries`` table, by its permalink (:func:`permalink`). Bare read.

    ``{key, node, parent, name, path, removed}``: ``parent`` is the plane
    it sits in as the browser names it, ``name`` its name there, ``path``
    its named path through that plane (``/home/growth/roadmap``), as a
    cell path spells it (:func:`~nuspace.utils.tree.path_of`). ``removed``
    when its entry or one above it carries a removal stamp: the restore
    path reads it. ``None`` when the key names no entry: malformed, no
    node, no entry in that plane, or a plane not in the space. Cost:
    O(depth).
    """
    at = entry_at(key)

    def read(parent: nu.Str, node: nu.Str) -> nu.Dict:
        chain = entry_chain(parent, node)
        there = (
            (chain.len() > 0)
            .and_(Space.nodes.contains(node))
            .and_(Space.entries[parent].children.contains(node))
        )
        row = nu.Dict.of(
            key=key,
            node=node,
            parent=wire_id(parent),
            name=entry(parent, node).name.fallback(""),
            path=path_of(chain),
            removed=stamped(parent, node).or_(stamped_above(parent) != ""),
        )
        return nu.Dict(nu.If(there, row, None))

    return nu.Dict(nu.If(at.len() == 2, read(nu.Str(at[0]), nu.Str(at[1])), None))


def run_at(key: nu.StrArg) -> nu.List:
    """What a run key names, ``[run, exec]``: ``exec`` ``""`` for the run itself, ``[]`` for a malformed key. A read.

    ``<run>`` is a run, ``<run>/<exec key>`` one exec inside it, keyed as
    the run keys its execs (``Space.execs[run].cells``: a cell's id, or the
    chain below the run's cell joined by ``/``).
    """
    split = nu.Str(key).partition(KEY_SEP)
    run = nu.Str(split[0])
    return nu.List(nu.If(run != "", nu.List.of(run, split[2]), nu.Literal([])))


def _run_state(run: nu.StrArg) -> nu.Str:
    """What a run is doing, one of :data:`~nuspace.web.refs.space.STATES`. Bare read.

    Ended, by its exit as an exec's reads (failed, stopped, else idle).
    Started and not ended, running; not started yet, starting.
    """
    row = Space.runs[run]
    ended = nu.Str(nu.Switch(row.exit.fallback(""), _ENDED, default=STATE_IDLE))
    going = nu.If(row.started_at.exists(), STATE_RUNNING, STATE_STARTING)
    return nu.Str(nu.If(row.ended_at.exists(), ended, going))


def run_row(key: nu.StrArg) -> nu.Dict:
    """One run's row of the ``runs`` table, by its run key (:func:`run_at`). Bare read.

    ``{id, node, entry, state, error, started, ended}``: ``id`` is the key,
    ``node`` what runs, ``entry`` the permalink it was reached through
    (:func:`permalink`), ``state`` one of
    :data:`~nuspace.web.refs.space.STATES`, ``error`` its error when
    failed, else ``""``. ``started`` and ``ended`` are epoch seconds or
    ``None``. A run's own key reads the run; ``<run>/<exec key>`` reads
    that exec in it (:func:`status_of`), so one cell shown in two runs is
    two keys. ``None`` when the run is not there or the key is malformed.
    Cost: O(1), a few reads.
    """
    at = run_at(key)

    def read(run: nu.Str, cell: nu.Str) -> nu.Dict:
        row = Space.runs[run]
        chain = nu.List(row.cell.fallback([]))
        state = _run_state(run)
        own = nu.Dict.of(
            id=key,
            node=chain[-1],
            entry=permalink(chain),
            state=state,
            error=nu.If(state == STATE_FAILED, row.error.fallback(""), ""),
            started=row.started_at.fallback(None),
            ended=row.ended_at.fallback(None),
        )
        ex = Space.execs[run].cells[cell]
        status = nu.Dict(status_of(run, cell))
        node = nu.Str(ex.node.fallback(nu.Str(cell).rpartition(KEY_SEP)[2]))
        cells = nu.Dict.of(
            id=key,
            node=node,
            entry=permalink(nu.List(ex.cell.fallback(chain + nu.List.of(node)))),
            state=status["state"],
            error=status["error"],
            started=ex.started_at.fallback(None),
            ended=ex.ended_at.fallback(None),
        )
        there = Space.runs.contains(run).and_(chain.len() > 0)
        return nu.Dict(nu.If(there, nu.If(cell == "", own, cells), None))

    return nu.Dict(nu.If(at.len() == 2, read(nu.Str(at[0]), nu.Str(at[1])), None))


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


def plane_facts(plane: nu.StrArg) -> nu.Dict:
    """What a plane is, with no slot and no run: the part of :func:`plane_info` a tree row shows. Bare read.

    ``{plane_id, spec, label, cells, children, created_at, modified_at}``.
    ``spec`` is the name of the PlaneSpec it was made from, ``label`` that
    spec's as the listing holds it, ``""`` for none or one not installed.
    ``cells`` and ``children`` count its live cells and child planes, the
    counts the core ops keep (:func:`nuspace.plane.counts`). Times are
    epoch seconds, ``0`` for never. Cost: O(1), a few reads.
    """
    row = Space.nodes[plane]
    made = nu.Str(row.spec.fallback(""))
    counts = nu.Dict(nuspace.plane.counts(plane))
    return nu.Dict.of(
        plane_id=plane,
        spec=made,
        label=_spec_says("plane_labels", made),
        cells=counts["cells"],
        children=counts["planes"],
        created_at=row.created_at.fallback(0.0),
        modified_at=row.modified_at.fallback(0.0),
    )


def plane_info(sid: nu.StrArg, slot: nu.StrArg, plane: nu.StrArg) -> nu.Dict:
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
    return plane_facts(plane).merge(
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


def targets(before: nu.StrArg = "") -> nu.Dict:
    """One page of the planes a cell can be transferred to, newest first: ``{items, cursor}``. Bare read.

    ``items`` is each ``{id, title, icon}``: a live plane of class ``web``
    (it draws itself) that is not a system plane, what Move to and a tree
    drop offer. The browser leaves the cell's own plane out. The page reads
    :data:`TARGETS_PAGE` planes of every plane ever added, past ``before``
    (``""``: from the newest), and keeps the ones that qualify, so it may
    hold fewer, none even. ``cursor`` is the last plane read, the
    ``before`` of the next page, ``""`` once there are no more. Cost:
    O(:data:`TARGETS_PAGE`), a few reads each, whatever the space holds.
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

    every = Space.indexes.planes
    read = nu.List(
        nu.If(
            nu.Str(before) == "",
            nu.list(every.reversed_keys(limit=TARGETS_PAGE)),
            nu.list(every.reversed_keys(before=before, limit=TARGETS_PAGE)),
        )
    )
    cursor = nu.If(read.len() < TARGETS_PAGE, "", read[-1])
    items = read.iter().filter(target).map(look).to_list()
    return nu.Dict.of(items=items, cursor=cursor)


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
