"""``nuspace.web``: web, the browser's way into the space, with its own stores and its driver.

The sdk, what a program calls, is the ops (:mod:`.ops`), flat here::

    import nuspace.web as web

    web.params(), web.on_params()                     # a cell's own slot params
    web.restart_cell(sid, slot, cell)                 # run one cell again, brackets itself
    nuspace.atomic(web.tray(sid).open(plane, "side")) # put a plane in one tab's tray
    nuspace.atomic(web.link(row.link, plane))         # draw a link to a plane
    nuspace.atomic(web.plane_link(plane))             # {id, title, icon, href}: a PageLink table cell
    web.url(plane, {"id": 3})                         # its URL, plain python, for rows built outside a term
    nuspace.atomic(web.set_role("home", plane))       # make a plane the home

- :func:`init`, :func:`driver`: web's init, once per space, and its whole
  life as one term, for an assembly to run (:mod:`.device.driver`).
- :mod:`.shapes`: :class:`Web` (plane views and their layouts, recents, desks, roles) and :class:`Conn`
  (browser tabs, their slots and sidebar folds); :mod:`.stores`: their
  init terms and Conn's reset.
- :mod:`.ops`: the ops over them, all but the desks' and the layout's, one
  module a store; the specs listing (:mod:`.ops.specs`), URLs
  (:mod:`.ops.urls`), what the device reads (:mod:`.ops.info`) and the
  core ops SpaceRef runs (:mod:`.ops.space`) beside them.
- ``web.desks``: the desks (:mod:`.ops.desks`): their shape, rules and ops
  (``web.desks.add_plane``, ...); their drawing is :mod:`.refs.desks`.
- ``web.layout``: how a web plane arranges its cells (:mod:`.ops.layout`),
  rows of cells and strips, read and written whole (``web.layout.get``,
  ``web.layout.set``).
- :mod:`.refs`: the nodes a tab draws, protocol only: the shell and its
  slots, SpaceRef, the sidebar, the desks, the toaster, the tray. Imports
  no op, no driver, no device.
- :mod:`.drivers`: the device's driver piece per ref, the feeds writing
  those nodes and the arms hearing them.
- :mod:`.tab`: what runs in kernel carriers, for a cell drawing on a tab:
  the ``.web`` selector, where its ui lands, the worker's half of the
  session pipe. Never imports the device.
- :mod:`.device`: what runs in web's own process: the server and one arm
  per tab (:mod:`.device.connection`), nav, the specs scan at start, the
  host half of the session pipe.
- :func:`tray`: one tab's tray, driven from anywhere (:mod:`.ops.tray`).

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
        params,
        path,
        plane_link,
        resolve,
        restart_cell,
        restart_slot,
        reveal,
        set_role,
        set_shown,
        set_slot_params,
        set_slots,
        set_view,
        slot_id,
        tray,
        view,
        viewer_of,
        visit,
    )
    from .ops.urls import url
    from .shapes import (
        RECENTS_CAP,
        ROLES,
        VIEWER_EXPLORER,
        VIEWER_PLANE,
        VIEWERS,
        WIDTHS,
        Conn,
        Slot,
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
    "VIEWER_EXPLORER",
    "VIEWER_PLANE",
    "WEB_STORE",
    "WIDTHS",
    "Conn",
    "Slot",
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
    "params",
    "path",
    "plane_link",
    "resolve",
    "restart_cell",
    "restart_slot",
    "reveal",
    "set_role",
    "set_shown",
    "set_slot_params",
    "set_slots",
    "set_view",
    "slot_id",
    "tray",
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
    "expand": ".ops",
    "href": ".ops",
    "link": ".ops",
    "on_params": ".ops",
    "open_tab": ".ops",
    "params": ".ops",
    "path": ".ops",
    "plane_link": ".ops",
    "resolve": ".ops",
    "restart_cell": ".ops",
    "restart_slot": ".ops",
    "reveal": ".ops",
    "set_role": ".ops",
    "set_shown": ".ops",
    "set_slot_params": ".ops",
    "set_slots": ".ops",
    "set_view": ".ops",
    "slot_id": ".ops",
    "tray": ".ops",
    "view": ".ops",
    "viewer_of": ".ops",
    "visit": ".ops",
    "url": ".ops.urls",
    "RECENTS_CAP": ".shapes",
    "ROLES": ".shapes",
    "VIEWER_EXPLORER": ".shapes",
    "VIEWER_PLANE": ".shapes",
    "VIEWERS": ".shapes",
    "WIDTHS": ".shapes",
    "Conn": ".shapes",
    "Slot": ".shapes",
    "Tab": ".shapes",
    "View": ".shapes",
    "Web": ".shapes",
    "CONN_STORE": ".stores",
    "WEB_STORE": ".stores",
}

#: The public names that are modules of their own.
_MODULES = {"desks": ".ops.desks", "layout": ".ops.layout"}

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
    elif name in _MODULES:
        found = import_module(_MODULES[name], __name__)
    elif name in _SUBMODULES:
        found = import_module(f".{name}", __name__)
    else:
        msg = f"module {__name__!r} has no attribute {name!r}"
        raise AttributeError(msg)
    globals()[name] = found
    return found
