"""The sidebar feed: one arm per interaction, all in parallel, for one tab. Host only.

Two families:

- **browser to store.** A sidebar event runs one op over its own fields.
  A failure toasts on the tab (:meth:`~nuspace.web.utils.Arms.event`).
- **store to browser.** What the tree shows changed; the arm ships it again.

**A lazy tree.** The tab sees the planes under root, and under each branch
it has open (``Conn.connections[sid].expanded``), never the whole space. A
branch is walked from its plane's entries, keeping the planes whose entry
is live (cells are drawn in the plane, never in the tree), in sibling
order. Every plane is listed, dot-named ones too: the row says ``hidden``
and the browser hides it behind its switch.
A row ships its children only when its branch is open, ``[]`` otherwise,
and the walk goes down from root through shipped rows only, so a branch
left open under a closed one lists nothing until its parent opens again.
A pane opening on a plane opens every branch above it for the tab
(``web.reveal``, from the device's pane arm), so the tree reships with
that plane's row in it: the browser reveals and highlights a deep plane
off its own tree, never climbing past what it holds.

**Rows.** A row carries its plane's name (its entry's), icon, ``spec``,
``system`` (the browser offers no delete for a plane ``cell.remove``
refuses) and ``hidden`` (its name starts with ``.``). The
browser falls back to the registered PlaneSpec's icon when the plane has
none.

**Watches.** The tree ships again when an entry is added, renamed,
reordered, moved, removed or restored, a node's icon changes, or the tab
opens or closes a branch. A cell writing its state or the kernel
writing a run never wakes it. Level, with no re-checks: a missed notification leaves
the tree stale until the next change.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nuspace
from nu.lang import UNSET, Unset
from nuspace.cell import CellRef
from nuspace.errors import Missing
from nuspace.ops.brackets import atomic
from nuspace.shapes.node import PLANE, ROOT
from nuspace.shapes.space import Space
from nuspace.specs import registered_name
from nuspace.utils import keys_of
from nuspace.utils.tree import entry, parent_of
from nuspace.web import ops as web
from nuspace.web.shapes import Conn
from nuspace.web.sidebar import interactions
from nuspace.web.sidebar.interactions import KIND_PLANE, KIND_SPACE, ROOT_ID
from nuspace.web.sidebar.ref import registered_entries
from nuspace.web.specs import Specs, rescan
from nuspace.web.utils import Arms, field_str, placed


if TYPE_CHECKING:
    from collections.abc import Sequence

    from nuspace.specs import PlaneSpec
    from nustd.ui.core import Ref


__all__ = ["create", "node", "rows", "sidebar_feed"]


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
        nuspace.cell.move(CellRef.of("~", plane), before=before, after=after),
        nuspace.cell.transfer(CellRef.of("~", plane), under, before=before, after=after),
    )


def _kids(plane: nu.StrArg) -> nu.List:
    """A branch's listed children: its child planes whose entry is live, in sibling order. O(its entries)."""
    kids = nuspace.plane.children(plane)
    return kids.iter().filter(lambda n: Space.nodes[nu.Str(n)].kind == PLANE).to_list()


def _row(plane: nu.Str, parent: nu.StrArg, children: nu.Nu) -> nu.Dict:
    """One plane as a browser row, under ``parent``: the entry it was reached through."""
    row = Space.nodes[plane]
    name = nu.Str(entry(parent, plane).name.fallback(""))
    return nu.Dict.of(
        id=plane,
        kind=KIND_PLANE,
        title=name,
        parent=nu.If(nu.Str(parent) == ROOT, ROOT_ID, parent),
        children=children,
        spec=row.spec.fallback(""),
        icon=row.icon.fallback(""),
        system=row.system.fallback(False),
        hidden=name.startswith("."),
    )


class _Walk(nu.Shape):
    """A walk down the tab's open branches: the level to go down from, the rows walked."""

    level = nu.ObjectRef.slot()
    walked = nu.ObjectRef.slot()


def rows(sid: nu.StrArg, *, into: nu.Ref) -> nu.Nu:
    """The tab's tree as browser rows, set into ``into``: the space row, then the open branches.

    Walked down from root a level at a time: a branch is walked only when
    it is open and its own row was shipped, so a branch left open under a
    closed one, or under a removed plane, lists nothing.
    ``parent`` is on every row: the browser takes the first self parenting
    row as the root, so a plane row without one would become it. Bare
    term, no bracket: the caller brackets it, so the whole tree is one
    read. Cost: O(rows shipped): the children of root and of each branch
    walked, plus one level per depth walked.

    Args:
        sid: The tab.
        into: A ref set to ``[space, *planes]``, each ``{id, kind, title,
            parent, children}``, planes with ``spec``, ``icon``, ``system``
            and ``hidden`` too.
    """
    expanded = Conn.connections[sid].expanded
    space = nu.Dict.of(id=ROOT_ID, kind=KIND_SPACE, title="", parent=ROOT_ID, children=_kids(ROOT))
    level, walked = _Walk.level, _Walk.walked

    def with_open(held: nu.ObjectRef) -> nu.Nu:
        opened = nu.List(held)

        def under(at: nu.Nu) -> nu.List:
            """A shipped row's children as rows, with their own children when open."""
            got = nu.Dict(at)
            parent = node(nu.str(got["id"]))

            def one(kid: nu.Nu) -> nu.Dict:
                plane = nu.Str(kid)
                return _row(plane, parent, nu.If(opened.contains(plane), _kids(plane), []))

            return nu.List(got["children"]).iter().map(one).to_list()

        down = walked.set(nu.List(walked) + nu.List(level)) >> level.set(
            nu.List(level).iter().map(under).flatten().to_list()
        )
        walk = nu.WhileDo(nu.List(level).len() > 0, down)
        done = into.set(nu.List(walked))
        return nu.let(_Walk, walk >> done, level=nu.List.of(space), walked=nu.List.create())

    return nu.let(with_open, held=keys_of(expanded))


def create(
    planes: Sequence[PlaneSpec],
    spec: nu.Nu,
    parent_id: nu.Nu,
    title: nu.Nu,
    id_into: nu.Ref,
    name_into: nu.Ref,
) -> nu.Nu:
    """A plane from the registered PlaneSpec ``spec`` names, through its install, in ``parent_id``.

    The spec's install with the browser's placement: the parent and the
    title typed, so a spec that dedups (a once per space plane) decides in
    its own install. Brackets itself. An empty ``title`` is no name wanted:
    the install names it, its id when it does not. ``id_into`` and
    ``name_into`` are set to what it made. The empty plane is a spec of
    nuverse's (nuspace ships no prog).

    Raises:
        Missing: No registered PlaneSpec of that name.
    """
    specs = {registered_name(p): p for p in planes}
    name = nu.Str(spec)

    def made(found: PlaneSpec) -> nu.Nu:
        return found.install(
            found,
            parent=node(parent_id),
            name=nu.Str(title),
            id_into=id_into,
            name_into=name_into,
        )

    unknown = nu.Raise(nu.Str("no plane spec ") + name, exc_cls=Missing)
    return nu.SwitchDo(name, {key: made(found) for key, found in specs.items()}, default=unknown)


def _changes(sid: nu.StrArg) -> list[nu.Nu]:
    """What reships the tree: entries added, renamed, reordered, stamped; icons; folds."""
    entries = Space.entries
    return [
        atomic(entries.on_children_change()),
        atomic(entries.on_descendants_change("*", "children")),
        # An entry added or deleted, then a rename or a stamp on its fields.
        atomic(entries.on_descendants_change("*", "children", "*")),
        atomic(entries.on_descendants_change("*", "children", "*", "*")),
        atomic(Space.nodes.on_descendants_change("*", "icon")),
        # A reorder writes only the ordered dict's own order rows, which no
        # pattern hears; it bumps its plane's ``version``, so a move in any
        # plane the tree may show is heard (and so is any cell write).
        atomic(Space.nodes.on_descendants_change("*", "version")),
        atomic(Conn.connections[sid].expanded.on_change()),
    ]


def _ship(sidebar: Ref, sid: nu.StrArg) -> nu.Nu:
    """The tree read in one snapshot, then shipped."""

    def ship(tree: nu.ObjectRef) -> nu.Nu:
        return atomic(rows(sid, into=tree)) >> interactions.set_tree(sidebar, nu.List(tree))

    return nu.let(ship, tree=[])


def _reloaded(sidebar: Ref, specs: Specs) -> nu.Nu:
    """The reload chip: the device's listing scanned again, the popup's entries shipped again."""
    entries = nu.host(lambda _: registered_entries(specs.registry.planes.values()), name="Entries")
    return rescan(specs) >> interactions.set_registered(sidebar, nu.List(entries(0)))


def sidebar_feed(
    sidebar: Ref,
    sid: nu.StrArg,
    planes: Sequence[PlaneSpec],
    toasts: Ref,
    specs: Specs | None = None,
) -> nu.Nu:
    """The sidebar of one tab, live, as one term. Built per tab, never ends.

    Args:
        sidebar: The shell's sidebar ref.
        sid: The tab, whose row must exist before this runs.
        planes: The registered PlaneSpecs, what ``plane.create`` can make
            beside the empty one.
        toasts: The tab's toast ref, where a failed event shows.
        specs: The device's listing, scanned again by the reload chip.
            None: no reload arm.
    """
    arms = Arms("sidebar", toasts)
    reload = (
        []
        if specs is None
        else [
            arms.event(
                "specs.reload",
                interactions.on_reload_specs(sidebar),
                lambda _: _reloaded(sidebar, specs),
            )
        ]
    )

    def made(event: nu.Nu) -> nu.Nu:
        spec, parent = field_str(event, "spec"), field_str(event, "parent_id")
        return arms.created(
            sid,
            field_str(event, "token"),
            lambda id_into, name_into: create(
                planes, spec, parent, field_str(event, "title"), id_into, name_into
            ),
        )

    def moved(plane: nu.Str, event: nu.Nu) -> nu.Nu:
        under = node(field_str(event, "parent_id"))
        return placed(event, lambda **at: atomic(_placed(plane, under, **at)))

    return nu.ParallelAsync(
        arms.states("tree", _changes(sid), _ship(sidebar, sid)),
        arms.event("create", interactions.on_create_plane(sidebar), made),
        arms.plane_event(
            "rename",
            interactions.on_rename_plane(sidebar),
            lambda p, ev: atomic(nuspace.cell.rename(CellRef.of("~", p), field_str(ev, "title"))),
        ),
        arms.plane_event(
            "delete",
            interactions.on_delete_plane(sidebar),
            lambda p, _: atomic(nuspace.cell.remove(CellRef.of("~", p))),
        ),
        arms.plane_event("move", interactions.on_move_plane(sidebar), moved),
        arms.plane_event(
            "icon",
            interactions.on_set_icon(sidebar),
            lambda p, ev: atomic(nuspace.cell.set_icon(p, field_str(ev, "icon"))),
        ),
        arms.plane_event(
            "expand", interactions.on_expand(sidebar), lambda p, _: atomic(web.expand(sid, p))
        ),
        arms.plane_event(
            "collapse",
            interactions.on_collapse(sidebar),
            lambda p, _: atomic(web.collapse(sid, p)),
        ),
        *reload,
    )
