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
  life as one term, for an assembly to run (:mod:`.device.driver`).
- :mod:`.shapes`: :class:`Web` (plane views and their layouts, recents, desks, roles) and :class:`Conn`
  (browser tabs, their panes and sidebar folds); :mod:`.stores`: their
  init terms and Conn's reset.
- :mod:`.ops`: the ops over them, all but the desks' and the layout's, one
  module a store; the specs listing (:mod:`.ops.specs`) and URLs
  (:mod:`.ops.urls`) beside them.
- ``web.desks``: the desks (:mod:`.ops.desks`): their shape, rules and ops
  (``web.desks.add_plane``, ...); their drawing is :mod:`.refs.desks`.
- ``web.layout``: how a web plane arranges its cells (:mod:`.ops.layout`),
  rows of cells and strips, read and written whole (``web.layout.get``,
  ``web.layout.set``).
- :mod:`.refs`: the nodes a tab draws, protocol only: the shell, the
  toaster, the sidebar, the viewer and its panes, the desks. Imports no op,
  no driver, no device.
- :mod:`.drivers`: the device's driver piece per ref, the feeds writing
  those nodes and the arms hearing them.
- :mod:`.tab`: what runs in kernel carriers, for a cell drawing on a tab:
  the ``.web`` selector, where its ui lands, the worker's half of the
  session pipe, the cell's own pane. Never imports the device.
- :mod:`.device`: what runs in web's own process: the server and one arm
  per tab (:mod:`.device.connection`), nav, the specs scan at start, the
  host half of the session pipe.

Every name here loads on first use, so importing this package loads
nothing else: a worker reaching :mod:`.refs` or :mod:`.tab` pulls in no op
it does not use, and no device.
"""

from importlib import import_module
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from .device.driver import driver, init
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


#: Where each public name lives, loaded on first use.
_PUBLIC = {
    "driver": ".device.driver",
    "init": ".device.driver",
    "close_tab": ".ops",
    "collapse": ".ops",
    "desks": ".ops",
    "expand": ".ops",
    "href": ".ops",
    "layout": ".ops",
    "link": ".ops",
    "on_params": ".ops",
    "open_tab": ".ops",
    "pane_id": ".ops",
    "params": ".ops",
    "path": ".ops",
    "plane_link": ".ops",
    "resolve": ".ops",
    "restart_cell": ".ops",
    "restart_pane": ".ops",
    "reveal": ".ops",
    "set_pane_params": ".ops",
    "set_panes": ".ops",
    "set_role": ".ops",
    "set_view": ".ops",
    "view": ".ops",
    "viewer_of": ".ops",
    "visit": ".ops",
    "url": ".ops.urls",
    "RECENTS_CAP": ".shapes",
    "ROLES": ".shapes",
    "VIEWER_INSPECTOR": ".shapes",
    "VIEWER_WEB": ".shapes",
    "VIEWERS": ".shapes",
    "WIDTHS": ".shapes",
    "Conn": ".shapes",
    "Pane": ".shapes",
    "Tab": ".shapes",
    "View": ".shapes",
    "Web": ".shapes",
    "CONN_STORE": ".stores",
    "WEB_STORE": ".stores",
    "pane": ".tab.here",
}

#: The subpackages, reachable as attributes like any imported one.
_SUBMODULES = frozenset(
    {
        "device",
        "drivers",
        "ops",
        "refs",
        "shapes",
        "stores",
        "tab",
        "utils",
    }
)


def __getattr__(name: str) -> object:
    """A public name or a subpackage, loaded on first use and kept."""
    if name in _PUBLIC:
        found = getattr(import_module(_PUBLIC[name], __name__), name)
    elif name in _SUBMODULES:
        found = import_module(f".{name}", __name__)
    else:
        msg = f"module {__name__!r} has no attribute {name!r}"
        raise AttributeError(msg)
    globals()[name] = found
    return found
