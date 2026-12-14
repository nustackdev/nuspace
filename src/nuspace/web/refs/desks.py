"""The desks as one node on the browser's tree, beside the sidebar and the slots.

The browser keeps what it ships (every desk, every role) and draws nothing
for it. The stage, the sidebar and the router read that copy. The title and
icon of a plane on a desk are the space store's (:mod:`.space`), as for
every other surface. Roles ride here too: ``/``, the nav section and
the desks all resolve against them.

Everything the desks node says and hears, in the browser's own words.

- **Events**, browser to host. One path per op under ``<desks>.ops.``.
- **Writes**, host to browser, on the node's own path, tagged with an
  ``op`` key. Per desk: ``set_desk {desk_id, desk}`` replaces that one
  desk, ``drop_desk {desk_id}`` lets it go. The desks' order rides
  ``desks.insert {ids, after}``, ``desks.remove {ids}`` and
  ``desks.clear {}``, the grammar of :mod:`.lists`. ``set_roles``
  replaces the roles.

Nothing here reads or writes a store. Which op an event runs is
:mod:`nuspace.web.drivers.desks`. Desk ids are minted by the browser: ``desk.create`` carries
the id of the desk being created.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from nuspace.web.refs._base import MountedRef, event, write


if TYPE_CHECKING:
    from nu.lang import DictArg, ListArg, Nu, StrArg
    from nustd.ui.core import Changed, Ref


__all__ = [
    "DesksRef",
    "desks_clear",
    "desks_insert",
    "desks_remove",
    "drop_desk",
    "on_create_desk",
    "on_delete_desk",
    "on_move_desk",
    "on_rename_desk",
    "on_set_role",
    "on_write_items",
    "set_desk",
    "set_roles",
]


# --- Writes: host -> browser --------------------------------------------------


def set_desk(desks: Ref, desk_id: StrArg, desk: DictArg) -> Nu:
    """Replace one desk, ``{name, items}``, whole."""
    return write(desks, "set_desk", desk_id=desk_id, desk=desk)


def drop_desk(desks: Ref, desk_id: StrArg) -> Nu:
    """Let one desk go: deleted."""
    return write(desks, "drop_desk", desk_id=desk_id)


def desks_insert(desks: Ref, ids: ListArg[str], after: StrArg) -> Nu:
    """Desk ids, in order, right after ``after`` (``""``: first) in the sidebar. One held moves."""
    return write(desks, "desks.insert", ids=ids, after=after)


def desks_remove(desks: Ref, ids: ListArg[str]) -> Nu:
    """Desk ids out of the sidebar's order."""
    return write(desks, "desks.remove", ids=ids)


def desks_clear(desks: Ref) -> Nu:
    """No desk in the sidebar's order: what follows rebuilds it."""
    return write(desks, "desks.clear")


def set_roles(desks: Ref, roles: DictArg) -> Nu:
    """Replace the roles: ``{home, settings, search}``, each a plane id."""
    return write(desks, "set_roles", roles=roles)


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

    def set_desk(self, desk_id: StrArg, desk: DictArg) -> Nu:
        """Replace one desk."""
        return set_desk(self, desk_id, desk)

    def drop_desk(self, desk_id: StrArg) -> Nu:
        """Let one desk go."""
        return drop_desk(self, desk_id)

    def set_roles(self, roles: DictArg) -> Nu:
        """Replace the roles: role to plane id."""
        return set_roles(self, roles)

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
