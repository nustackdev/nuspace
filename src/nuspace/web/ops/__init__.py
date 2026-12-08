"""``nuspace.web.ops``: the ops over the web device's stores, one module a store.

- :mod:`.web`: over Web, how each plane shows, the recents and the roles
  (the desk ops are :mod:`nuspace.web.ops.desks.ops`).
- :mod:`.conn`: over Conn, the open tabs and their panes, and what a cell on
  a pane reads: its params, its pane, links to planes.

Both flat here::

    from nuspace.web import ops

    nuspace.atomic(ops.set_view(plane, width="board"))

Safe for a worker to import: it pulls in no server.
"""

from .conn import (
    close_tab,
    collapse,
    created,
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
)
from .web import set_role, set_view, view, viewer_of, visit


__all__ = [
    "close_tab",
    "collapse",
    "created",
    "expand",
    "href",
    "link",
    "on_params",
    "open_tab",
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
    "view",
    "viewer_of",
    "visit",
]
