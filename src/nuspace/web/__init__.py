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
  life as one term, for an assembly to run (:mod:`.server.driver`). Loaded
  on first use, so importing this package loads no server module.
- :mod:`.shapes`: :class:`Web` (plane views and their layouts, recents, desks, roles) and :class:`Conn`
  (browser tabs, their panes and sidebar folds); :mod:`.stores`: their
  init terms and Conn's reset.
- :mod:`.ops`: the ops over them, all but the desks' and the layout's, one
  module a store; the specs listing (:mod:`.ops.specs`) and URLs
  (:mod:`.ops.urls`) beside them.
- :mod:`.ui`: the frame and its regions, the nodes a tab draws and the feeds
  writing them: the shell, the toaster, the sidebar, the viewer and its
  panes, the desks.
- ``web.desks``: the desks (:mod:`.ops.desks`): their shape, rules and ops
  (``web.desks.add_plane``, ...); their drawing is :mod:`.ui.desks`.
- ``web.layout``: how a web plane arranges its cells (:mod:`.ops.layout`),
  five pane areas of rows of cells and strips, read and written whole
  (``web.layout.get``, ``web.layout.set``).
- :mod:`.tab`: what runs in kernel carriers, for a cell drawing on a tab:
  the ``.web`` selector, the worker's half of the session pipe, the cell's
  own pane. Never imports the server.
- :mod:`.server`: what runs in web's own process: the server and one arm
  per tab (:mod:`.server.device`), nav, the specs scan at start, the host
  half of the session pipe.

Safe for a worker to import: nothing imported here pulls in a server.
"""

from typing import TYPE_CHECKING

from .ops import (
    close_tab,
    collapse,
    desks,
    expand,
    href,
    layout,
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
from .ops.urls import url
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
from .tab.here import pane


if TYPE_CHECKING:
    from .server.driver import driver, init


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


def __getattr__(name: str) -> object:
    """:func:`init` and :func:`driver`, loaded from :mod:`.server.driver` on first use."""
    if name in ("driver", "init"):
        from .server import driver as built

        found = getattr(built, name)
        globals()[name] = found
        return found
    msg = f"module {__name__!r} has no attribute {name!r}"
    raise AttributeError(msg)
