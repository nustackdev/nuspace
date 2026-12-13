"""The desks as one node on the browser's tree, beside the sidebar and the viewer.

Write only, like the toaster: the browser keeps what it ships (every desk,
every role, the title and icon of every plane on a desk) and draws nothing
for it. The stage, the sidebar and the router read that copy. Roles ride here too: ``/``, the nav section and
the desks all resolve against them.

Everything the desks node says and hears, in the browser's own words.

- **Events**, browser to host. One path per op under ``<desks>.ops.``.
- **Writes**, host to browser. Three, on the node's own path, tagged with an
  ``op`` key. Each replaces what the browser held: no deltas.

Nothing here reads or writes a store. Which op an event runs is
:mod:`nuspace.web.drivers.desks`. Desk ids are minted by the browser: ``desk.create`` carries
the id of the desk being created.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from nuspace.web.refs._base import MountedRef, event, write


if TYPE_CHECKING:
    from nu.lang import DictArg, ListArg, Nu
    from nustd.ui.core import Changed, Ref


__all__ = [
    "DesksRef",
    "on_create_desk",
    "on_delete_desk",
    "on_move_desk",
    "on_rename_desk",
    "on_set_role",
    "on_write_items",
    "set_desks",
    "set_roles",
    "set_titles",
]


# --- Writes: host -> browser --------------------------------------------------


def set_desks(desks: Ref, held: DictArg, order: ListArg[str]) -> Nu:
    """Replace every desk: ``{desk_id: {name, items}}``, each desk whole, and ``order``, their ids in sidebar order."""
    return write(desks, "set_desks", desks=held, order=order)


def set_roles(desks: Ref, roles: DictArg) -> Nu:
    """Replace the roles: ``{home, settings, search}``, each a plane id."""
    return write(desks, "set_roles", roles=roles)


def set_titles(desks: Ref, titles: DictArg) -> Nu:
    """Replace the looks of the planes any desk links to: ``{plane_id: {title, icon}}``."""
    return write(desks, "set_titles", titles=titles)


# --- Events: browser -> host --------------------------------------------------


def on_create_desk(desks: Ref) -> Changed:
    """``{desk_id, desk}``, ``desk`` as ``{name, items}``, last among the desks. The browser minted ``desk_id``."""
    return event(desks, "desk.create")


def on_rename_desk(desks: Ref) -> Changed:
    """``{desk_id, name}``."""
    return event(desks, "desk.rename")


def on_write_items(desks: Ref) -> Changed:
    """``{writes: [{desk_id, sets, deletes, order}]}``: item writes on one desk or more, as one commit.

    ``sets`` item id to item (no id in it), ``deletes`` and ``order`` item
    ids. A move across desks is one event: a delete on one desk, a set on
    the other.
    """
    return event(desks, "items.write")


def on_delete_desk(desks: Ref) -> Changed:
    """``{desk_id}``."""
    return event(desks, "desk.delete")


def on_move_desk(desks: Ref) -> Changed:
    """``{desk_id, before}``. ``before`` the desk it goes in front of, ``""`` for last."""
    return event(desks, "desk.move")


def on_set_role(desks: Ref) -> Changed:
    """``{role, plane_id}``. Sets or changes a role, there is no remove."""
    return event(desks, "role.set")


class DesksRef(MountedRef):
    """The desks and the roles, as one browser node: its writes and what it hears."""

    _wire_type: ClassVar[str] = "DesksRef"

    def set_desks(self, desks: DictArg, order: ListArg[str]) -> Nu:
        """Replace every desk: desk id to desk dict, and their ids in creation order."""
        return set_desks(self, desks, order)

    def set_roles(self, roles: DictArg) -> Nu:
        """Replace the roles: role to plane id."""
        return set_roles(self, roles)

    def set_titles(self, titles: DictArg) -> Nu:
        """Replace the looks of the desk planes: plane id to ``{title, icon}``."""
        return set_titles(self, titles)

    def on_create_desk(self) -> Changed:
        """``{desk_id, desk}``, ``desk`` as ``{name, items}``."""
        return on_create_desk(self)

    def on_rename_desk(self) -> Changed:
        """``{desk_id, name}``."""
        return on_rename_desk(self)

    def on_write_items(self) -> Changed:
        """``{writes: [{desk_id, sets, deletes, order}]}``, one commit."""
        return on_write_items(self)

    def on_delete_desk(self) -> Changed:
        """``{desk_id}``."""
        return on_delete_desk(self)

    def on_move_desk(self) -> Changed:
        """``{desk_id, before}``."""
        return on_move_desk(self)

    def on_set_role(self) -> Changed:
        """``{role, plane_id}``."""
        return on_set_role(self)
