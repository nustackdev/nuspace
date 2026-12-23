"""``nuspace.web.ops``: the ops over the web device's stores, one module a store, and what the device reads.

- :mod:`.web`: over Web, which viewer draws a plane, the recents and the roles
  (the desk ops are :mod:`nuspace.web.ops.desks.ops`).
- :mod:`.slots`: over Conn, the open tabs and their slots.
- :mod:`.tray`: one tab's tray, asked through Conn.
- :mod:`.links`: what a cell in a slot reads: its params, its slot, links
  to planes.
- :mod:`.space`: the core ops SpaceRef runs that take more than one call.
- :mod:`.info`: what the device reads off the space to hand a tab.

The store ops flat here::

    from nuspace.web import ops

    nuspace.atomic(ops.set_role("home", plane))

Safe for a worker to import: it pulls in no server.
"""

from .links import href, link, on_params, params, path, plane_link, resolve, slot_id
from .slots import (
    close_tab,
    collapse,
    expand,
    open_tab,
    page_branch,
    page_explorer,
    restart_cell,
    restart_slot,
    reveal,
    set_slot_params,
    set_slots,
    watch,
)
from .tray import Tray, tray
from .web import set_role, viewer_of, visit


__all__ = [
    "Tray",
    "close_tab",
    "collapse",
    "expand",
    "href",
    "link",
    "on_params",
    "open_tab",
    "page_branch",
    "page_explorer",
    "params",
    "path",
    "plane_link",
    "resolve",
    "restart_cell",
    "restart_slot",
    "reveal",
    "set_role",
    "set_slot_params",
    "set_slots",
    "slot_id",
    "tray",
    "viewer_of",
    "visit",
    "watch",
]
