"""The web device's two stores: Web (plane views, recents, desks, roles) and Conn (browser tabs).

Each its own root and tag, its own store (where it lives is the
assembly's call), so a space opened without the web device carries no
web data. Core never reads
them; they name node and run ids only::

    Web                                  persistent
      views[plane_id]                    View: editable, width, layout
        layout                           {area: [row]}, top left body right bottom
      recents                            [cell chain], most recent first, capped
      desks[desk_id]                     Desk, in sidebar order
        name                             the desk's name
        entries[item_id]                 plane item or strip, in desk order
      desks_seeded                       True once Favorites was seeded
      roles[role]                        plane id: home, settings, search

    Conn                                 cleared when web starts
      listing                            the installed specs, as the menus offer them
      connections[sid]                   Tab
        order                            [pane id], the panes left to right
        panes[pane_id]                   Pane: plane, params, run, restart
        expanded[plane_id]               sidebar folds open in this tab
"""

from __future__ import annotations

import nu
import nustd.kv


__all__ = [
    "CLASS",
    "RECENTS_CAP",
    "ROLES",
    "VIEWERS",
    "VIEWER_INSPECTOR",
    "VIEWER_WEB",
    "WIDTH",
    "WIDTHS",
    "Conn",
    "Created",
    "Desk",
    "Pane",
    "Tab",
    "View",
    "Web",
]


#: The class the web device's ``.web`` selector wraps (:mod:`nuspace.web.tab.selectors`):
#: a cell that draws on a tab.
#:
#: Given at creation, never derived. A spec's install gives it to the
#: drawing cells it makes; the starter cell added from a tab (the viewer's
#: ``cell.create`` with no spec) gets it; code adding a drawing cell by hand
#: passes ``classes=["web"]``. A cell without it runs headless, from a tab
#: too.
CLASS = "web"

#: How many planes ``Web.recents`` keeps. Past it the oldest drops.
RECENTS_CAP = 50

#: The jobs a plane fills for the shell, the keys of ``Web.roles``: the nav
#: section's rows, ``/`` (home) and Cmd+K (search) resolve through them.
ROLES = ("home", "settings", "search")

#: How wide a plane's content runs in its pane, ``View.width``: the most it
#: takes, never more than the pane. ``doc`` is the reading measure, ``board``
#: a dashboard's, ``full`` the whole pane. The browser draws them.
WIDTHS = ("doc", "board", "full")

#: The width of a plane with none set.
WIDTH = "doc"

#: The viewer for a plane with ui: its cells drawn through the web driver. Its panes own a run.
VIEWER_WEB = "web"

#: The viewer for a plane without ui: read-only, it runs nothing.
VIEWER_INSPECTOR = "inspector"

#: Which viewer draws a plane in a pane (``web.viewer_of``). The browser's contract.
VIEWERS = (VIEWER_WEB, VIEWER_INSPECTOR)


class View(nu.Shape):
    """How a plane shows on the web: its row at ``Web.views[id]``, written by ``web.set_view``.

    Not an "on the web" flag: every plane shows, and one with no row shows
    with the defaults. ``editable`` (its cells can be edited) defaults to
    true, false for a system plane; ``width`` (one of :data:`WIDTHS`) to
    :data:`WIDTH`. Readers go through ``web.view`` for the defaults.

    ``layout`` is how the plane draws its cells: one plain dict of areas,
    read and written whole, so a move between areas is one write. Each area
    (``top``, ``left``, ``body``, ``right``, ``bottom``) is a list of rows,
    each ``{kind: "cell", cell}`` or ``{kind: "strip", columns: [{cells,
    share}]}``; the rails (``left``, ``right``) hold cell rows only. An older
    value, a plain list of rows, reads as body. ``Plane.cells`` stays which
    cells are on the plane; the layout only arranges them. Internal: only
    ``web.layout.get`` and ``web.layout.set`` read or write it, and both
    reconcile it with the cells (:mod:`nuspace.web.ops.layout`). Missing, the
    plane draws each cell on its own row in body.
    """

    editable = nustd.kv.BoolRef.slot()
    width = nustd.kv.StrRef.slot()
    layout = nustd.kv.ObjectRef.slot()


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


class Pane(nu.Shape):
    """One open pane of a tab: ``Conn.connections[sid].panes[pane_id]``.

    A pane has its own id, minted by the browser, so one plane can show in
    two panes of one tab, each with its own params, run and ui. ``plane`` is
    the plane it shows, fixed for the pane's life (another plane is another
    pane). ``params`` is what the pane's cells read as their own, str to
    str, written whole. ``run`` is the run nav keeps for the pane (a
    web-viewer pane's; an inspector pane has none). ``restart`` is a token:
    a new one asks nav to restart that run. ``opened`` is a token minted
    when the pane opens, never changed after: a pane closed and opened again
    is a new open, even when the tab's order reads the same before and after
    (the viewer keys its arms on it).
    """

    plane = nustd.kv.StrRef.slot()
    params = nustd.kv.PrimitiveDictRef.slot()
    run = nustd.kv.StrRef.slot()
    restart = nustd.kv.StrRef.slot()
    opened = nustd.kv.StrRef.slot()


class Created(nu.Shape):
    """What a create the tab sent made: ``Conn.connections[sid].created[token]``."""

    id = nustd.kv.StrRef.slot()
    name = nustd.kv.StrRef.slot()


class Tab(nu.Shape):
    """One browser tab: ``Conn.connections[sid]``.

    ``order`` is its panes' ids left to right, rewritten whole as the
    browser sends it. ``panes`` holds each open pane's data by pane id, so
    nav and params write one pane without touching the order. ``expanded``
    is the plane ids whose sidebar branch is open in this tab. ``created``
    is what each create the tab sent made, by the throwaway token the
    browser sent it with: the browser never mints ids.
    """

    order = nustd.kv.ListRef.slot(str)
    panes = nustd.kv.DictRef.slot(Pane)
    expanded = nustd.kv.DictRef.slot(bool)
    created = nustd.kv.DictRef.slot(Created)


class Conn(nu.Shape):
    """The root of the Conn store, and its tag. Cleared by one commit when web starts.

    ``listing`` is the installed specs as the tabs' menus offer them, plain
    data read and written whole: written by each scan (web's driver as it
    starts, the sidebar's reload chip), read by every tab
    (:mod:`nuspace.web.ops.specs`).
    """

    listing = nustd.kv.PrimitiveDictRef.slot()
    connections = nustd.kv.DictRef.slot(Tab)
