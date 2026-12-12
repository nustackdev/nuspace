"""The web device's two stores: Web (plane views, recents, desks, roles) and Conn (browser tabs).

Each its own root and tag, its own store (where it lives is the
assembly's call), so a space opened without the web device carries no
web data. Core never reads
them; they name node and run ids only::

    Web                                  persistent
      views[plane_id]                    View: editable, width, layout
        layout                           [row], a cell or a strip, top to bottom
      recents                            [cell chain], most recent first, capped
      desks[desk_id]                     Desk, in sidebar order
        name                             the desk's name
        entries[item_id]                 plane item or strip, in desk order
      desks_seeded                       True once Favorites was seeded
      roles[role]                        plane id: home, settings, search

    Conn                                 cleared when web starts
      listing                            the installed specs, as the menus offer them
      connections[sid]                   Tab
        order                            [slot id], the slots left to right
        slots[slot_id]                   Slot: plane, params, run, restart, opened, viewer, shown
        expanded[plane_id]               sidebar folds open in this tab
        created[token]                   what a create the tab sent made
        tray[command_id]                 tray commands waiting for the tab, in order
"""

from __future__ import annotations

import nu
import nustd.kv


__all__ = [
    "CLASS",
    "RECENTS_CAP",
    "ROLES",
    "VIEWERS",
    "VIEWER_EXPLORER",
    "VIEWER_PLANE",
    "WIDTH",
    "WIDTHS",
    "Conn",
    "Created",
    "Desk",
    "Slot",
    "Tab",
    "View",
    "Web",
]


#: The class the web device's ``.web`` selector wraps (:mod:`nuspace.web.tab.selectors`):
#: a cell that draws on a tab.
#:
#: Given at creation, never derived. A spec's install gives it to the
#: drawing cells it makes; the starter cell added from a tab (SpaceRef's
#: ``create`` with no spec) gets it; code adding a drawing cell by hand
#: passes ``classes=["web"]``. A cell without it runs headless, from a tab
#: too.
CLASS = "web"

#: How many planes ``Web.recents`` keeps. Past it the oldest drops.
RECENTS_CAP = 50

#: The jobs a plane fills for the shell, the keys of ``Web.roles``: the nav
#: section's rows, ``/`` (home) and Cmd+K (search) resolve through them.
ROLES = ("home", "settings", "search")

#: How wide a plane's content runs in its slot, ``View.width``: the most it
#: takes, never more than the slot. ``doc`` is the reading measure, ``board``
#: a dashboard's, ``full`` the whole slot. The browser draws them.
WIDTHS = ("doc", "board", "full")

#: The width of a plane with none set.
WIDTH = "doc"

#: The viewer for a plane that draws itself: its prog drives its PlaneRef. Its slots own a run.
VIEWER_PLANE = "plane"

#: The viewer for a plane that does not draw itself: read-only, it runs nothing.
VIEWER_EXPLORER = "explorer"

#: Which viewer draws a plane in a slot (``web.viewer_of``). The browser's contract.
VIEWERS = (VIEWER_PLANE, VIEWER_EXPLORER)


class View(nu.Shape):
    """How a plane shows on the web: its row at ``Web.views[id]``, written by ``web.set_view``.

    Not an "on the web" flag: every plane shows, and one with no row shows
    with the defaults. ``editable`` (its cells can be edited) defaults to
    true, false for a system plane; ``width`` (one of :data:`WIDTHS`) to
    :data:`WIDTH`. Readers go through ``web.view`` for the defaults.

    ``layout`` is how the plane draws its cells: one plain list of rows,
    read and written whole, each ``{kind: "cell", cell}`` or ``{kind:
    "strip", columns: [{cells, share}]}``. ``Plane.cells`` stays which cells
    are on the plane; the layout only arranges them. Internal: only
    ``web.layout.get`` and ``web.layout.set`` read or write it, and both
    reconcile it with the cells (:mod:`nuspace.web.ops.layout`). Missing, the
    plane draws each cell on its own row.
    """

    editable = nustd.kv.BoolRef.slot()
    width = nustd.kv.StrRef.slot()
    layout = nustd.kv.PrimitiveListRef.slot()


class Desk(nu.Shape):
    """A desk: ``Web.desks[desk_id]``. A named, ordered collection of items.

    ``entries`` is every item by item id, in the desk's order: each a plain
    dict read and written whole, a plane item ``{kind: "plane", original,
    recent?}`` or a strip ``{kind: "strip", columns}``. The id is the key,
    never in the value. The slot is ``entries`` because a shape ref has
    ``items`` of its own; the vocab and the ops say item.
    """

    name = nustd.kv.StrRef.slot()
    entries = nustd.kv.OrderedDictRef.slot(nustd.kv.PrimitiveDictRef)


class Web(nu.Shape):
    """The root of the Web store, and its tag.

    ``views`` is how each plane shows, by plane id, for the planes that
    set one. ``recents`` is cell chains (lists of ids from root, what a
    ``Cell`` holds), most recent first, at most :data:`RECENTS_CAP`, a
    small list: a rename moves the shown path, a move falls back to the id.
    A removed plane keeps its entries; readers skip it.

    ``desks`` is every desk by desk id (:class:`Desk`), ordered: the order
    the sidebar draws them in, set by placement, not by id.
    ``desks_seeded`` is set once the Favorites desk was made, so closing it
    never brings it back. ``roles``
    is the plane id each of :data:`ROLES` resolves to, seeded with the
    system planes; set and changed, never removed.
    """

    views = nustd.kv.DictRef.slot(View)
    recents = nustd.kv.PrimitiveListRef.slot()
    desks = nustd.kv.OrderedDictRef.slot(Desk)
    desks_seeded = nustd.kv.BoolRef.slot()
    roles = nustd.kv.DictRef.slot(str)


class Slot(nu.Shape):
    """One open slot of a tab: ``Conn.connections[sid].slots[slot_id]``. A record, not a component.

    A slot has its own id, minted by the browser, so one plane can show in
    two slots of one tab, each with its own params, run and ui. ``plane`` is
    the plane it shows, fixed for the slot's life (another plane is another
    slot). ``params`` is what its cells read as their own, str to str,
    written whole. ``run`` is the run nav keeps for it (a plane viewer
    slot's; an explorer slot has none). ``restart`` is a token: a new one
    asks nav to restart that run. ``opened`` is a token minted when the slot
    opens, never changed after: a slot closed and opened again is a new
    open, even when the tab's order reads the same before and after (the
    drivers key their arms on it).

    ``viewer`` is the browser's override, ``""`` for the rule
    (:func:`~nuspace.web.ops.viewer_of`), else one of :data:`VIEWERS`.
    ``shown`` is the ids the browser shows in the slot, one CellFrame each:
    exactly what the CellFrame driver feeds, written whole.
    """

    plane = nustd.kv.StrRef.slot()
    params = nustd.kv.PrimitiveDictRef.slot()
    run = nustd.kv.StrRef.slot()
    restart = nustd.kv.StrRef.slot()
    opened = nustd.kv.StrRef.slot()
    viewer = nustd.kv.StrRef.slot()
    shown = nustd.kv.PrimitiveListRef.slot()


class Created(nu.Shape):
    """What a create the tab sent made: ``Conn.connections[sid].created[token]``."""

    id = nustd.kv.StrRef.slot()
    name = nustd.kv.StrRef.slot()


class Tab(nu.Shape):
    """One browser tab: ``Conn.connections[sid]``.

    ``order`` is its slots' ids left to right, rewritten whole as the
    browser sends it. ``slots`` holds each open slot's record by slot id, so
    nav and params write one slot without touching the order. ``expanded``
    is the plane ids whose sidebar branch is open in this tab. ``created``
    is what each create the tab sent made, by the throwaway token the
    browser sent it with: the browser never mints ids. ``tray`` is the tray
    commands asked for this tab and not yet sent to it, each ``{op, plane,
    mode}`` by its own id, in order (:mod:`nuspace.web.ops.tray`).
    """

    order = nustd.kv.ListRef.slot(str)
    slots = nustd.kv.DictRef.slot(Slot)
    expanded = nustd.kv.DictRef.slot(bool)
    created = nustd.kv.DictRef.slot(Created)
    tray = nustd.kv.OrderedDictRef.slot(nustd.kv.PrimitiveDictRef)


class Conn(nu.Shape):
    """The root of the Conn store, and its tag. Cleared by one commit when web starts.

    ``listing`` is the installed specs as the tabs' menus offer them, plain
    data read and written whole: written by each scan (web's driver as it
    starts, the sidebar's reload chip), read by every tab
    (:mod:`nuspace.web.ops.specs`).
    """

    listing = nustd.kv.PrimitiveDictRef.slot()
    connections = nustd.kv.DictRef.slot(Tab)
