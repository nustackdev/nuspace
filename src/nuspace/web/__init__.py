"""``nuspace.web``: web, the browser's way into the space, with its own stores and its driver.

The sdk, what a program calls, is the ops (:mod:`.ops`), flat here::

    import nuspace.web as web

    nuspace.atomic(web.set_view(plane, width="board"))  # how a plane shows on the web
    web.params(), web.on_params()                     # a cell's own pane params
    web.pane().follow("bottom")                       # a cell's own pane, its scroll
    web.restart_cell(sid, cell)                       # run one cell again, brackets itself
    nuspace.atomic(web.link(row.link, plane))         # draw a link to a plane
    nuspace.atomic(web.plane_link(plane))             # {id, title, icon, href}: a PageLink table cell
    web.url(plane, {"id": 3})                         # its URL, plain python, for rows built outside a term
    nuspace.atomic(web.set_role("home", plane))       # make a plane the home

- :func:`init`, :func:`driver`: web's init, once per space, and its whole
  life as one term, for an assembly to run (:mod:`.driver`). The driver
  imports the server only when called.
- :mod:`.shapes`: :class:`Web` (plane views and their layouts, recents, desks, roles) and :class:`Conn`
  (browser tabs, their panes and sidebar folds); :mod:`.stores`: their
  init terms and Conn's reset.
- :mod:`.ops`: the ops over them, all but the desks'.
- :mod:`.desks`: the desks: their ops (``web.desks.add_plane``, ...), the
  browser node and feed, the desk pruner.
- :mod:`.layout`: how a web plane arranges its cells, rows of cells and
  strips, read and written whole (``web.layout.get``, ``web.layout.set``).
- :mod:`.items`: desk item ids, placing, and the shape and share rules layouts share.
- :mod:`.home`: Home and the home indexer; :mod:`.planes`: every plane
  the device ships with, made by :func:`init` (search and settings live there).
- :mod:`.nav`: the driver running what the panes show.
- :mod:`.device`: the server and one arm per tab, the sidebar, viewer and
  desks feeds under it. Imported by the driver only when built: it pulls
  in the web server.

Safe for a worker to import: nothing imported here pulls in a server.
"""

from . import desks, layout
from .driver import driver, init
from .here import pane
from .interactions import url
from .ops import (
    close_tab,
    collapse,
    expand,
    href,
    link,
    on_params,
    open_tab,
    pane_id,
    params,
    path,
    plane_link,
    resolve,
    restart_cell,
    restart_pane,
    reveal,
    set_pane_params,
    set_panes,
    set_role,
    set_view,
    view,
    viewer_of,
    visit,
)
from .shapes import (
    RECENTS_CAP,
    ROLES,
    VIEWER_INSPECTOR,
    VIEWER_WEB,
    VIEWERS,
    WIDTHS,
    Conn,
    Pane,
    Tab,
    View,
    Web,
)
from .stores import CONN_STORE, WEB_STORE


__all__ = [
    "CONN_STORE",
    "RECENTS_CAP",
    "ROLES",
    "VIEWERS",
    "VIEWER_INSPECTOR",
    "VIEWER_WEB",
    "WEB_STORE",
    "WIDTHS",
    "Conn",
    "Pane",
    "Tab",
    "View",
    "Web",
    "close_tab",
    "collapse",
    "desks",
    "driver",
    "expand",
    "href",
    "init",
    "layout",
    "link",
    "on_params",
    "open_tab",
    "pane",
    "pane_id",
    "params",
    "path",
    "plane_link",
    "resolve",
    "restart_cell",
    "restart_pane",
    "reveal",
    "set_pane_params",
    "set_panes",
    "set_role",
    "set_view",
    "url",
    "view",
    "viewer_of",
    "visit",
]
