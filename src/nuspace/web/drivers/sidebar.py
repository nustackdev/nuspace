"""The sidebar driver: the tab's lazy planes tree, fed into its space store, and its folds. Host only.

**A lazy tree.** The tab sees the planes under root, and under each branch
it has open (``Conn.connections[sid].expanded``), never the whole space.
A branch lists its plane's live child planes in sibling order, off the
child planes index: cells are never read here. Every plane is listed,
dot-named ones too: the browser hides those behind its switch. A slot
opening on a plane opens every branch above it for the tab
(``web.reveal``, from the device's slot arm), so the branches down to that
plane ship: the browser reveals and highlights a deep plane off its own
tree, never climbing past what it holds. A plane past its branch's first
page is not in the tree until the tab pages to it, so it shows no
highlight until then: a known gap.

**The tree is the space store's.** A branch ships to the tab's SpaceRef
(:mod:`nuspace.web.refs.space`) by change: ``tree.insert``, ``tree.remove``
and ``tree.clear`` of child plane ids, ``tree.more`` when the plane holds
more than the branch shows, and ``set_nodes`` with only the rows that
changed (:func:`~nuspace.web.ops.info.node_row`). Every write to a plane is
a core op the browser sends SpaceRef (:mod:`.space`); the sidebar's own
node hears only its folds, its pages and the specs rescan.

**One arm per open branch**, root's included, born and cancelled as the
tab folds and unfolds. A branch is a window: the first page of its child
planes (``Conn.connections[sid].expanded[plane]``, a page more each time
the tab asks with ``plane.page``). Its order follower re-reads the window
when the plane's child planes index moves (a child plane added, removed,
restored, moved, transferred) or the window grows, and ships what changed
against what it shipped. Its rows follow each child plane in the window:
its icon, classes, kind and its entry (a rename). So a keystroke, a cell
added or a write in a closed branch reship nothing, and a rename reships
one row. A branch closed ships ``tree.clear``. Each follower re-reads a
few times in its first second (``nu.RECHECK_AFTER``).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nuspace
from nu.lang import UNSET, Unset
from nuspace.ops.brackets import atomic
from nuspace.shapes.node import PLANE, ROOT
from nuspace.shapes.space import Space
from nuspace.utils import keys_of
from nuspace.web import ops as web
from nuspace.web.drivers._arms import Arms
from nuspace.web.drivers.cellframe import row_feed
from nuspace.web.ops.info import node_row, store_id, wire_id
from nuspace.web.ops.specs import entries, rescan
from nuspace.web.refs import sidebar as interactions
from nuspace.web.refs.lists import ListOps, ship_ops
from nuspace.web.shapes import PAGE, Conn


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


def branch(plane: nu.StrArg, *, limit: nu.IntArg | Unset = UNSET) -> nu.List:
    """One branch's rows: the live child planes of ``plane``, in sibling order, the first ``limit``. Bare read.

    Off the child planes index (:func:`nuspace.plane.child_planes`), so a
    plane's cells are never read. Root's branch is the top level. Each row
    is the node as the space store holds it (:func:`~nuspace.web.ops.info.node_row`).
    Cost: O(the rows read), a few reads each.
    """
    kids = nuspace.plane.child_planes(plane, limit=limit)
    return nu.List(kids).iter().map(lambda k: node_row(nu.Str(k), plane)).to_list()


def _window(sid: nu.StrArg, plane: nu.Str) -> nu.Dict:
    """What a branch shows: ``{ids, more}``, its first page of child planes and whether there are more. Bare read."""
    size = nu.Int(Conn.connections[sid].expanded[plane].fallback(PAGE))
    read = nu.List(nuspace.plane.child_planes(plane, limit=size + 1))
    return nu.Dict.of(ids=read[:size], more=read.len() > size)


def _branch(arms: Arms, space: SpaceRef, sid: nu.StrArg, plane: nu.Str) -> nu.Nu:
    """One open branch: its window's order by change, and each row in it, live.

    The order follower starts from ``tree.clear`` and an empty list sent,
    then on every wake re-reads the window and ships the ops that turn
    what it sent into it, and ``tree.more`` when that flips. Woken by the
    plane's child planes index (an id put or deleted, the order moved) and
    the window's size: never by a cell. On its way out (the branch closed,
    the tab gone) it ships ``tree.clear``. Cost a wake: O(window).
    """
    parent = wire_id(plane)
    index = Space.indexes.child_planes[plane].ids
    size = Conn.connections[sid].expanded[plane]

    def wake() -> nu.Nu:
        return atomic(
            nu.OnAny(index.on_children_change(), index.on_order_change(), size.on_change())
        )

    def order(sent: nu.ObjectRef, more: nu.ObjectRef) -> nu.Nu:
        def ship(held: nu.ObjectRef) -> nu.Nu:
            got = nu.Dict(held)
            ids = nu.List(got["ids"])
            sends = ship_ops(
                ListOps(nu.List(sent), ids),
                lambda i, a: space.tree_insert(parent, i, a),
                lambda i: space.tree_remove(parent, i),
            )
            flipped = nu.IfDo(
                nu.Object(got["more"]) != nu.Object(more),
                space.tree_more(parent, nu.Bool(got["more"])) >> more.set(got["more"]),
            )
            return sends >> sent.set(ids) >> flipped

        passed = arms.guard(nu.let(ship, held=atomic(_window(sid, plane))), "branch")
        return space.tree_clear(parent) >> nu.Reconcile(wake(), passed, after=nu.RECHECK_AFTER)

    ids = nu.List(nu.Dict(_window(sid, plane))["ids"])
    rows = nu.ReconcileLatestEach(
        atomic(ids),
        wake(),
        lambda k: row_feed(arms, space, plane, nu.Str(k), framed=False, drops=False),
        after=nu.RECHECK_AFTER,
    )
    followed = nu.let(order, sent=nu.List.create(), more=None)
    closed = nu.TryCatch(space.tree_clear(parent), catch=lambda _: nu.Noop())
    live = nu.TryCatch(nu.ParallelAsync(followed, rows), finally_=closed)
    return arms.kept(live, "branch")


def _tree(arms: Arms, space: SpaceRef, sid: nu.StrArg) -> nu.Nu:
    """The tab's tree: an arm for root's branch and one per branch the tab has open. Never ends.

    A fold or a reveal adds or cancels arms; the others go on untouched. A
    branch's page growing restarts nothing here: its own follower hears it.
    """
    expanded = Conn.connections[sid].expanded

    # Folds hold more than planes (a Specs group is ``ext:<package>``, a plane
    # gone since stays folded open): only a live plane has a branch. One point
    # read a fold.
    def plane(p: nu.ObjectRef) -> nu.Bool:
        return (nu.Str(p) != ROOT).and_(Space.nodes[nu.Str(p)].kind.fallback("") == PLANE)

    others = keys_of(expanded).iter().filter(plane).to_list()
    opened = nu.List.of(ROOT) + nu.List(others)
    each = nu.ReconcileLatestEach(
        atomic(opened),
        atomic(expanded.on_children_change()),
        lambda at: _branch(arms, space, sid, nu.Str(at)),
        after=nu.RECHECK_AFTER,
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
        arms.plane_event(
            "page",
            interactions.on_page(sidebar),
            lambda p, _: atomic(web.page_branch(sid, store_id(p))),
        ),
        arms.event("specs.reload", interactions.on_reload_specs(sidebar), lambda _: rescan()),
    )
