"""The sidebar feed: one arm per interaction, all in parallel, for one tab. Host only.

Two families:

- **browser to store.** A sidebar event runs one op over its own fields.
  A failure toasts on the tab (:meth:`~nuspace.web.drivers._arms.Arms.event`).
- **store to browser.** What the tree shows changed; the arm ships it again.

**A lazy tree.** The tab sees the planes under root, and under each branch
it has open (``Conn.connections[sid].expanded``), never the whole space.
A branch lists its plane's live child planes in sibling order, off the
child planes index: cells are drawn in the plane, never in the tree, and
never read here. Every plane is listed, dot-named ones too: the row says
``hidden`` and the browser hides it behind its switch. A pane opening on a
plane opens every branch above it for the tab (``web.reveal``, from the
device's pane arm), so the branches down to that plane ship: the browser
reveals and highlights a deep plane off its own tree, never climbing past
what it holds.

**One arm per open branch**, root's included, born and cancelled as the
tab folds and unfolds. An arm watches its plane's ``Children.modified_at``
(a child plane added, removed, restored, moved, renamed or transferred)
and each child plane's ``icon``, and ships ``set_branch``: the branch's ids
in order and only the rows that changed, nothing when nothing did. So a
keystroke, a cell added or a write in a closed branch reship nothing, and
a rename reships one row. A branch closed ships empty. Level, with no
re-checks: a missed notification leaves the branch stale until its next
change.

**Rows.** A row carries its plane's name (its entry's), icon, ``spec``,
``system`` (the browser offers no delete for a plane ``cell.remove``
refuses) and ``hidden`` (its name starts with ``.``). The
browser falls back to the registered PlaneSpec's icon when the plane has
none.

**A row's info is asked for, never watched.** A ``plane.info`` (a row's
menu opening) is answered once with ``set_plane_info``: the plane's facts
(:func:`~nuspace.web.drivers.viewer.plane_facts`), no pane and no run.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nuspace
from nu.lang import UNSET, Unset
from nuspace.cell import Cell
from nuspace.ops.brackets import atomic
from nuspace.shapes.node import ROOT
from nuspace.shapes.space import Space
from nuspace.utils import keys_of
from nuspace.utils.tree import entry, parent_of
from nuspace.web import ops as web
from nuspace.web.drivers._arms import Arms, field_str, placed
from nuspace.web.drivers.viewer import plane_facts
from nuspace.web.ops.specs import entries, installed, rescan
from nuspace.web.refs import sidebar as interactions
from nuspace.web.refs.sidebar import KIND_PLANE, ROOT_ID
from nuspace.web.shapes import Conn


if TYPE_CHECKING:
    from collections.abc import Iterable

    from nuspace.specs import PlaneSpec
    from nustd.ui.core import Ref


__all__ = ["branch", "create", "node", "registered_entries", "sidebar_feed"]


def registered_entries(planes: Iterable[PlaneSpec]) -> list[dict]:
    """The popup's entries, ``{name, label, group, icon, description, tags}`` in registry order.

    Plain data, as the listing holds them (:func:`nuspace.web.ops.specs.entries`).
    """
    return entries(planes)


def node(parent_id: nu.Nu) -> nu.Str:
    """The store's plane for a browser parent id: :data:`ROOT_ID` is root."""
    return nu.Str(nu.Switch(parent_id, {ROOT_ID: ROOT}, default=parent_id))


def _placed(
    plane: nu.StrArg,
    under: nu.StrArg,
    *,
    before: nu.StrArg | Unset = UNSET,
    after: nu.StrArg | Unset = UNSET,
) -> nu.Nu:
    """A drag in the tree: a move among siblings under its own parent, a transfer under another.

    One drag event always names the parent; the parent read and the write
    land in the caller's bracket, so they are one commit.
    """
    same = nu.Str(under) == parent_of(plane)
    return nu.IfDo(
        same,
        nuspace.cell.move(Cell.from_id(plane), before=before, after=after),
        nuspace.cell.transfer(Cell.from_id(plane), under, before=before, after=after),
    )


def _row(plane: nu.Str, parent: nu.StrArg) -> nu.Dict:
    """One plane as a browser row, under ``parent``: the entry it was reached through.

    No ``children``: those are its own branch's, shipped by that branch's arm while it is open.
    """
    row = Space.nodes[plane]
    name = nu.Str(entry(parent, plane).name.fallback(""))
    return nu.Dict.of(
        id=plane,
        kind=KIND_PLANE,
        title=name,
        parent=nu.If(nu.Str(parent) == ROOT, ROOT_ID, parent),
        spec=row.spec.fallback(""),
        icon=row.icon.fallback(""),
        system=row.system.fallback(False),
        hidden=name.startswith("."),
    )


def branch(plane: nu.StrArg) -> nu.List:
    """One branch's rows: the live child planes of ``plane``, in sibling order. Bare read.

    Off the child planes index (:func:`nuspace.plane.child_planes`), so a
    plane's cells are never read. Root's branch is the top level. Cost:
    O(child planes), a few reads each.
    """
    kids = nuspace.plane.child_planes(plane)
    return nu.List(kids).iter().map(lambda k: _row(nu.Str(k), plane)).to_list()


def create(
    spec: nu.Nu,
    parent_id: nu.Nu,
    title: nu.Nu,
    id_into: nu.Ref,
    name_into: nu.Ref,
) -> nu.Nu:
    """A plane from the installed PlaneSpec ``spec`` names, through its install, in ``parent_id``.

    The spec's install with the browser's placement: the parent and the
    title typed, so a spec that dedups (a once per space plane) decides in
    its own install. Brackets itself. An empty ``title`` is no name wanted:
    the install names it, its id when it does not. ``id_into`` and
    ``name_into`` are set to what it made. The empty plane is a spec of
    nuverse's (nuspace ships no prog). The spec is found and its install
    built only when the create runs (:func:`~nuspace.web.ops.specs.installed`):
    the tab holds no spec, so a package installed since it opened is found.

    Raises:
        Missing: No installed PlaneSpec of that name.
    """
    return installed(
        "planes",
        spec,
        parent=node(parent_id),
        title=title,
        id_into=id_into,
        name_into=name_into,
    )


class _Shipped(nu.Shape):
    """What a branch arm shipped last: its ids in order, and its rows by id."""

    ids = nu.ObjectRef.slot()
    rows = nu.ObjectRef.slot()


def _branch(arms: Arms, sidebar: Ref, plane: nu.Str) -> nu.Nu:
    """One open branch: its rows shipped as a diff, again when its entries or a child plane's icon change.

    Watches the plane's ``Children.modified_at`` (a child added, removed,
    restored, moved, renamed or transferred in or out; also any cell write
    to its entries, which then ships nothing) and the ``icon`` of each child
    plane, re-subscribed when the children move. Ships ``set_branch`` only
    when the order or a row differs from what it shipped last, with only
    the rows that differ. On its way out (the branch closed, the tab gone)
    it ships the branch empty, as a closed branch shows. Cost a wake:
    O(child planes).
    """
    parent = nu.Str(nu.If(plane == ROOT, ROOT_ID, plane))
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
        moved = (nu.Object(listed) != nu.Object(ids)).or_(fresh.len() > 0)
        send = interactions.set_branch(sidebar, parent, nu.List(listed), fresh)
        return nu.IfDo(moved, send >> ids.set(nu.List(listed)) >> rows.set(by_id))

    ship = arms.guard(nu.let(got, held=atomic(branch(plane))), "branch")

    def icons(at: nu.Nu) -> nu.Nu:
        kids = nu.list(at)
        change = nu.OnAny(
            stamp.on_change(),
            nu.OnAnyEach(kids, lambda k: Space.nodes[nu.Str(k)].icon.on_change()),
        )
        return nu.Reconcile(atomic(change), ship)

    kids = atomic(nu.tuple(nuspace.plane.child_planes(plane)))
    live = nu.ReconcileLatest(kids, atomic(stamp.on_change()), icons)
    closed = nu.TryCatch(
        interactions.set_branch(sidebar, parent, [], []), catch=lambda _: nu.Noop()
    )
    held = nu.TryCatch(live, finally_=closed)
    return arms.kept(nu.let(_Shipped, held, ids=None, rows=nu.Dict.create()), "branch")


def _tree(arms: Arms, sidebar: Ref, sid: nu.StrArg) -> nu.Nu:
    """The tab's tree: an arm for root's branch and one per branch the tab has open. Never ends.

    A fold or a reveal adds or cancels arms; the others go on untouched.
    """
    expanded = Conn.connections[sid].expanded
    opened = nu.List.of(ROOT) + keys_of(expanded)
    each = nu.ReconcileLatestEach(
        atomic(opened),
        atomic(expanded.on_change()),
        lambda at: _branch(arms, sidebar, nu.Str(at)),
    )
    return arms.kept(each, "tree")


def sidebar_feed(sidebar: Ref, sid: nu.StrArg, toasts: Ref) -> nu.Nu:
    """The sidebar of one tab, live, as one term. Never ends.

    The reload chip scans the installed specs again (:func:`~nuspace.web.ops.specs.rescan`):
    every tab hears the new listing and ships its menus again.

    Args:
        sidebar: The shell's sidebar ref.
        sid: The tab, whose row must exist before this runs.
        toasts: The tab's toast ref, where a failed event shows.
    """
    arms = Arms("sidebar", toasts)

    def made(event: nu.Nu) -> nu.Nu:
        spec, parent = field_str(event, "spec"), field_str(event, "parent_id")
        return arms.created(
            sid,
            field_str(event, "token"),
            lambda id_into, name_into: create(
                spec, parent, field_str(event, "title"), id_into, name_into
            ),
        )

    def moved(plane: nu.Str, event: nu.Nu) -> nu.Nu:
        under = node(field_str(event, "parent_id"))
        return placed(event, lambda **at: atomic(_placed(plane, under, **at)))

    return nu.ParallelAsync(
        _tree(arms, sidebar, sid),
        arms.event("create", interactions.on_create_plane(sidebar), made),
        arms.plane_event(
            "rename",
            interactions.on_rename_plane(sidebar),
            lambda p, ev: atomic(nuspace.cell.rename(Cell.from_id(p), field_str(ev, "title"))),
        ),
        arms.plane_event(
            "delete",
            interactions.on_delete_plane(sidebar),
            lambda p, _: atomic(nuspace.cell.remove(Cell.from_id(p))),
        ),
        arms.plane_event("move", interactions.on_move_plane(sidebar), moved),
        arms.plane_event(
            "icon",
            interactions.on_set_icon(sidebar),
            lambda p, ev: atomic(nuspace.cell.set_icon(p, field_str(ev, "icon"))),
        ),
        arms.plane_event(
            "info",
            interactions.on_plane_info(sidebar),
            lambda p, _: nu.let(
                lambda held: interactions.set_plane_info(sidebar, nu.Dict(held)),
                held=atomic(plane_facts(p)),
            ),
        ),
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
