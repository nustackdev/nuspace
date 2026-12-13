"""The sidebar driver: the tab's lazy planes tree, fed into its space store, and its folds. Host only.

**A lazy tree.** The tab sees the planes under root, and under each branch
it has open (``Conn.connections[sid].expanded``), never the whole space.
A branch lists its plane's live child planes in sibling order, off the
child planes index: cells are never read here. Every plane is listed,
dot-named ones too: the browser hides those behind its switch. A slot
opening on a plane opens every branch above it for the tab
(``web.reveal``, from the device's slot arm), so the branches down to that
plane ship: the browser reveals and highlights a deep plane off its own
tree, never climbing past what it holds.

**The tree is the space store's.** A branch ships to the tab's SpaceRef
(:mod:`nuspace.web.refs.space`): ``set_planes {parent, ids}``, the branch in
order, and ``set_nodes`` with only the rows that changed
(:func:`~nuspace.web.ops.info.node_row`). Every write to a plane is a core
op the browser sends SpaceRef (:mod:`.space`); the sidebar's own node hears
only its folds and the specs rescan.

**One arm per open branch**, root's included, born and cancelled as the
tab folds and unfolds. An arm watches its plane's ``Children.modified_at``
(a child plane added, removed, restored, moved, renamed or transferred)
and each child plane's ``icon`` and ``classes``, and ships nothing when
nothing it shows moved. So a keystroke, a cell added or a write in a closed
branch reship nothing, and a rename reships one row. A branch closed ships
empty. Level, with no re-checks: a missed notification leaves the branch
stale until its next change.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nuspace
from nuspace.ops.brackets import atomic
from nuspace.shapes.node import ROOT
from nuspace.shapes.space import Space
from nuspace.utils import keys_of
from nuspace.web import ops as web
from nuspace.web.drivers._arms import Arms
from nuspace.web.ops.info import node_row, wire_id
from nuspace.web.ops.specs import entries, rescan
from nuspace.web.refs import sidebar as interactions
from nuspace.web.shapes import Conn


if TYPE_CHECKING:
    from collections.abc import Iterable

    from nuspace.specs import PlaneSpec
    from nustd.ui.core import Ref

    from ..refs.space import SpaceRef


__all__ = ["branch", "registered_entries", "sidebar_feed"]


def registered_entries(planes: Iterable[PlaneSpec]) -> list[dict]:
    """The popup's entries, ``{name, label, group, icon, description, tags}`` in registry order.

    Plain data, as the listing holds them (:func:`nuspace.web.ops.specs.entries`).
    """
    return entries(planes)


def branch(plane: nu.StrArg) -> nu.List:
    """One branch's rows: the live child planes of ``plane``, in sibling order. Bare read.

    Off the child planes index (:func:`nuspace.plane.child_planes`), so a
    plane's cells are never read. Root's branch is the top level. Each row
    is the node as the space store holds it (:func:`~nuspace.web.ops.info.node_row`).
    Cost: O(child planes), a few reads each.
    """
    kids = nuspace.plane.child_planes(plane)
    return nu.List(kids).iter().map(lambda k: node_row(nu.Str(k), plane)).to_list()


class _Shipped(nu.Shape):
    """What a branch arm shipped last: its ids in order, and its rows by id."""

    ids = nu.ObjectRef.slot()
    rows = nu.ObjectRef.slot()


def _branch(arms: Arms, space: SpaceRef, plane: nu.Str) -> nu.Nu:
    """One open branch: its order and changed rows shipped, again when its entries or a child plane change.

    Watches the plane's ``Children.modified_at`` (a child added, removed,
    restored, moved, renamed or transferred in or out; also any cell write
    to its entries, which then ships nothing) and the ``icon`` and
    ``classes`` of each child plane, re-subscribed when the children move.
    Ships ``set_planes`` when the order differs from what it shipped last
    and ``set_nodes`` with only the rows that differ. On its way out (the
    branch closed, the tab gone) it ships the branch empty, as a closed
    branch shows. Cost a wake: O(child planes).
    """
    parent = wire_id(plane)
    stamp = Space.entries[plane].modified_at
    ids, rows = _Shipped.ids, _Shipped.rows

    def got(held: nu.ObjectRef) -> nu.Nu:
        now = nu.List(held)
        listed = now.iter().map(lambda r: nu.Dict(r)["id"]).to_list()
        was = nu.Dict(rows)
        changed = now.iter().filter(lambda r: nu.Dict(r) != was.get_item(nu.Dict(r)["id"], None))
        fresh = nu.List(changed.to_list())
        by_id = nu.dict(now.iter().map(lambda r: nu.List.of(nu.Dict(r)["id"], r)).to_list())
        # ``ids`` is None before the first ship: an empty branch ships once too.
        moved = nu.Object(listed) != nu.Object(ids)
        rowed = nu.IfDo(fresh.len() > 0, space.set_nodes(fresh))
        ordered = nu.IfDo(moved, space.set_planes(parent, nu.List(listed)))
        return rowed >> ordered >> ids.set(nu.List(listed)) >> rows.set(by_id)

    ship = arms.guard(nu.let(got, held=atomic(branch(plane))), "branch")

    def icons(at: nu.Nu) -> nu.Nu:
        kids = nu.list(at)
        change = nu.OnAny(
            stamp.on_change(),
            nu.OnAnyEach(kids, lambda k: Space.nodes[nu.Str(k)].icon.on_change()),
            nu.OnAnyEach(kids, lambda k: Space.nodes[nu.Str(k)].classes.on_change()),
        )
        return nu.Reconcile(atomic(change), ship)

    kids = atomic(nu.tuple(nuspace.plane.child_planes(plane)))
    live = nu.ReconcileLatest(kids, atomic(stamp.on_change()), icons)
    closed = nu.TryCatch(space.set_planes(parent, []), catch=lambda _: nu.Noop())
    held = nu.TryCatch(live, finally_=closed)
    return arms.kept(nu.let(_Shipped, held, ids=None, rows=nu.Dict.create()), "branch")


def _tree(arms: Arms, space: SpaceRef, sid: nu.StrArg) -> nu.Nu:
    """The tab's tree: an arm for root's branch and one per branch the tab has open. Never ends.

    A fold or a reveal adds or cancels arms; the others go on untouched.
    """
    expanded = Conn.connections[sid].expanded
    opened = nu.List.of(ROOT) + keys_of(expanded)
    each = nu.ReconcileLatestEach(
        atomic(opened),
        atomic(expanded.on_change()),
        lambda at: _branch(arms, space, nu.Str(at)),
    )
    return arms.kept(each, "tree")


def sidebar_feed(sidebar: Ref, space: SpaceRef, sid: nu.StrArg, toasts: Ref) -> nu.Nu:
    """The sidebar of one tab, live, as one term. Never ends.

    The reload chip scans the installed specs again (:func:`~nuspace.web.ops.specs.rescan`):
    every tab hears the new listing and ships its menus again.

    Args:
        sidebar: The shell's sidebar ref, whose folds and reload chip it hears.
        space: The tab's SpaceRef, where the tree ships.
        sid: The tab, whose row must exist before this runs.
        toasts: The tab's toast ref, where a failed event shows.
    """
    arms = Arms("sidebar", toasts)
    return nu.ParallelAsync(
        _tree(arms, space, sid),
        arms.plane_event(
            "expand", interactions.on_expand(sidebar), lambda p, _: atomic(web.expand(sid, p))
        ),
        arms.plane_event(
            "collapse",
            interactions.on_collapse(sidebar),
            lambda p, _: atomic(web.collapse(sid, p)),
        ),
        arms.event("specs.reload", interactions.on_reload_specs(sidebar), lambda _: rescan()),
    )
