"""The desks: the desk shape and its rules (``model``), and the desk ops (``ops``) over ``Web.desks``.

The ops a program calls are re-exported here::

    import nuspace.web.ops.desks as desks

    nuspace.atomic(desks.add_plane(desk_id, plane))

Store-side only: what the tab draws of the desks (its node, its feed, what
it says and hears) is the region :mod:`nuspace.web.refs.desks`.
"""

from __future__ import annotations

from nuspace.web.ops.desks.ops import (
    add_item,
    add_plane,
    create_desk,
    delete_desk,
    get_desk,
    list_desks,
    move_desk,
    move_item,
    remove_item,
    rename_desk,
    reset_item,
    save_desk,
    set_item,
    write_items,
)


__all__ = [
    "add_item",
    "add_plane",
    "create_desk",
    "delete_desk",
    "get_desk",
    "list_desks",
    "move_desk",
    "move_item",
    "remove_item",
    "rename_desk",
    "reset_item",
    "save_desk",
    "set_item",
    "write_items",
]
