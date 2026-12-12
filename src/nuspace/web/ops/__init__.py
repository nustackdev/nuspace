"""``nuspace.web.ops``: the ops over the web device's stores, one module a store, and what the device reads.

- :mod:`.web`: over Web, how each plane shows, the recents and the roles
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
    created,
    expand,
    open_tab,
    restart_cell,
    restart_slot,
    reveal,
    set_shown,
    set_slot_params,
    set_slots,
)
from .tray import Tray, tray
from .web import set_role, set_view, view, viewer_of, visit


__all__ = [
    "Tray",
    "close_tab",
    "collapse",
    "created",
    "expand",
    "href",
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
    "view",
    "viewer_of",
    "visit",
]
