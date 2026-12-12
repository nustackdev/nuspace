"""The ops over Web: which viewer draws a plane, what was opened lately and which plane fills each role.

The desk ops are :mod:`nuspace.web.ops.desks.ops`. How a plane shows (its
width, its lock, its layout) is its prog's to keep, never Web's. Every op is
a bare term the caller brackets, as the core ops are: ``nuspace.atomic(...)`` in code without flows. Each
writes Web and may read Space to check a plane. Writes raise when they cannot
do what they say (:mod:`nuspace.errors`); reads that may find nothing give
NULL or a default.

Safe for a worker to import: it pulls in no server.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
from nuspace.errors import Refused
from nuspace.ops.run import chain_term
from nuspace.shapes.space import Space
from nuspace.utils.checks import a_plane, node_known, not_root
from nuspace.utils.tree import entry

from ..shapes import (
    CLASS,
    RECENTS_CAP,
    ROLES,
    VIEWER_EXPLORER,
    VIEWER_PLANE,
    Web,
)


if TYPE_CHECKING:
    from nuspace.cell import Cell


__all__ = [
    "set_role",
    "viewer_of",
    "visit",
]


def _plane_live(plane: nu.StrArg) -> nu.Nu:
    """The plane is in the space: a node, a container, not removed. Reads Space.

    Raises:
        Missing: No plane with that id.
        Removed: It is removed.
        Refused: It is a cell.
    """
    return a_plane(plane)


# --- Viewers -----------------------------------------------------------------------------


def viewer_of(plane: nu.StrArg, viewer: nu.StrArg = "") -> nu.Str:
    """Which viewer draws a plane in a slot: ``plane`` or ``explorer``. A read, never raises.

    ``viewer`` is the slot's override (``Slot.viewer``): given, it wins.
    ``""`` is the rule: the plane draws itself when it has the ``web`` class
    (:data:`~nuspace.web.shapes.CLASS`), the explorer draws any other, never
    by its cells. Installs and ``+`` give the class; code adding a plane that
    draws itself passes ``classes=["web"]``, as for cells. A plane viewer
    slot owns a run (nav), an explorer slot runs nothing. The browser applies
    the same rule. Cost: O(1), one read.
    """
    classes = nu.List(Space.nodes[plane].classes.fallback([]))
    by_rule = nu.If(classes.contains(CLASS), VIEWER_PLANE, VIEWER_EXPLORER)
    return nu.Str(nu.If(nu.Str(viewer) == "", by_rule, viewer))


# --- Recents ------------------------------------------------------------------------------


def _recent(chain: nu.Nu) -> nu.Bool:
    """Whether a visit to the plane ``chain`` ends on is kept: not system, its name not dot-led."""
    ids = nu.List(chain)
    node = nu.Str(ids[-1])
    name = entry(ids[-2], node).name.fallback("")
    system = nu.Bool(Space.nodes[node].system.fallback(False))
    return system.not_().and_(nu.Str(name).startswith(".").not_())


def visit(plane: Cell) -> nu.Nu:
    """Move a plane to the front of ``Web.recents``, as its cell chain. Past :data:`RECENTS_CAP` the oldest drops.

    The chain through the entry ``plane`` reaches (``Cell.from_id(id)``:
    its canonical one). A system plane, or one whose name starts with
    ``.``, is not kept. Cost: O(depth + recents), a list of at most :data:`RECENTS_CAP`.

    Raises:
        Missing: No plane with that id.
        Removed: It is removed.
        Refused: It is a cell, or root.
    """
    recents = Web.recents

    def moved(held: nu.ObjectRef) -> nu.Nu:
        ids = nu.List(held)
        kept = nu.List(
            nu.List(recents.fallback([]))
            .iter()
            .filter(lambda c: nu.Str(nu.List(c)[-1]) != nu.Str(ids[-1]))
            .to_list()
        )
        listed = (nu.List.of(ids) + kept)[:RECENTS_CAP]
        return nu.IfDo(_recent(ids), recents.set(listed))

    def checked(node: nu.ObjectRef, chain: nu.ObjectRef) -> nu.Nu:
        return _plane_live(nu.Str(node)) >> not_root(nu.Str(node), "visit") >> moved(chain)

    return nu.let(checked, node=plane.id, chain=chain_term(plane))


# --- Roles ------------------------------------------------------------------------------


def set_role(role: nu.StrArg, plane: nu.StrArg) -> nu.Nu:
    """Set or change the plane a role resolves to. There is no remove. Cost: O(1), 1 key.

    Reads Space to check the plane. A removed plane is not refused yet.

    Raises:
        Refused: ``role`` is none of :data:`~.shapes.ROLES`.
        Missing: No plane with that id.
    """
    known = nu.List.of(*ROLES).contains(role)
    return (
        nu.Ensure(known, "no role ", role, ", the roles are ", ", ".join(ROLES), exc_cls=Refused)
        >> node_known(plane, "plane")
        >> Web.roles.set_item(role, plane)
    )
