"""The ops over Web: how each plane shows, what was opened lately and which plane fills each role.

The desk ops are :mod:`nuspace.web.ui.desks.ops`; the layout ops
:mod:`nuspace.web.ui.viewer.layout.ops`. Every op is a bare term the caller brackets,
as the core ops are: ``nuspace.atomic(...)`` in code without flows. Each
writes Web and may read Space to check a plane. Writes raise when they cannot
do what they say (:mod:`nuspace.errors`); reads that may find nothing give
NULL or a default.

Safe for a worker to import: it pulls in no server.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
from nu.lang import UNSET, Unset
from nuspace.errors import Refused
from nuspace.ops.node import children as nuspace_children
from nuspace.ops.run import chain_term
from nuspace.shapes.node import CELL
from nuspace.shapes.space import Space
from nuspace.utils.checks import a_plane, node_known, not_root
from nuspace.utils.tree import entry

from ..shapes import (
    RECENTS_CAP,
    ROLES,
    VIEWER_INSPECTOR,
    VIEWER_WEB,
    WIDTH,
    WIDTHS,
    Web,
)


if TYPE_CHECKING:
    from nuspace.cell import Cell


__all__ = [
    "set_role",
    "set_view",
    "view",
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


# --- Views -------------------------------------------------------------------------------


def view(plane: nu.StrArg) -> nu.Dict:
    """How a plane shows: ``{editable, width}``, its ``Web.views`` row over the defaults. A read.

    ``editable`` defaults to true, false for a system plane; ``width`` to
    :data:`~nuspace.web.shapes.WIDTH`. Never raises: a plane with no node
    reads the defaults of a plane that is not system. Cost: O(1), 3 reads.
    """
    row = Web.views[plane]
    system = nu.Bool(Space.nodes[plane].system.fallback(False))
    return nu.Dict.of(
        editable=row.editable.fallback(system.not_()),
        width=row.width.fallback(WIDTH),
    )


def set_view(
    plane: nu.StrArg,
    *,
    layout: nu.ListArg[dict] | Unset = UNSET,
    editable: nu.BoolArg | Unset = UNSET,
    width: nu.StrArg | Unset = UNSET,
) -> nu.Nu:
    """Set how a plane shows on the web, only what is given: its ``Web.views`` row.

    Every plane shows on the web; this changes how. ``layout`` is written
    as ``web.layout.set`` writes it: checked on the shape, reconciled with
    the plane's cells. Cost: O(1) for the flags, O(rows + cells) with a
    layout.

    Args:
        plane: The plane.
        layout: Its cells' arrangement, rows of cells and strips.
        editable: Its cells can be edited in the browser.
        width: How wide its content runs in a pane, at most: ``doc``,
            ``board`` or ``full`` (:data:`~nuspace.web.shapes.WIDTHS`).

    Raises:
        Missing: No plane with that id.
        Removed: It is removed.
        Refused: It is a cell, not a width, or ``rows`` off the shape.
    """
    row = Web.views[plane]
    term = _plane_live(plane)
    if editable is not UNSET:
        term = term >> row.editable.set(editable)
    if width is not UNSET:
        term = term >> _width_ok(width) >> row.width.set(width)
    if layout is not UNSET:
        from ..ui.viewer.layout.ops import set as set_layout  # layout reads this module's shapes

        term = term >> set_layout(plane, layout)
    return term


def _width_ok(width: nu.StrArg) -> nu.Nu:
    """``width`` is one of :data:`~nuspace.web.shapes.WIDTHS`.

    Raises:
        Refused: It is not.
    """
    known = nu.List.of(*WIDTHS).contains(width)
    return nu.Ensure(known, "a width is ", ", ".join(WIDTHS), ", not ", width, exc_cls=Refused)


def _draws(node: nu.StrArg) -> nu.Bool:
    """Whether a node's prog draws: ``"ui"`` among its ``fabrics``. 1 read."""
    return nu.Bool(nu.List(Space.nodes[node].fabrics.fallback([])).contains("ui"))


def viewer_of(plane: nu.StrArg) -> nu.Str:
    """Which viewer draws a plane in a pane: ``web`` or ``inspector``. A read, never raises.

    ``Node.fabrics`` picks: the web viewer when the plane's prog or one of
    its live cells' progs draws (``"ui"`` among its fabrics), or when it has
    no cell yet (nothing to inspect, and the web viewer is where a first
    cell is added); the inspector otherwise, a plane whose cells all run
    without ui. A web-viewer pane owns a run (nav), an inspector pane runs
    nothing. Cost: O(the plane's entries), one read a cell.
    """
    kids = nu.List(nuspace_children(plane))
    cells = kids.iter().filter(lambda n: Space.nodes[nu.Str(n)].kind == CELL).to_list()
    drawn = nu.List(cells).iter().filter(lambda n: _draws(nu.Str(n))).to_list()
    web = _draws(plane).or_(nu.List(cells).len() == 0).or_(nu.List(drawn).len() > 0)
    return nu.Str(nu.If(web, VIEWER_WEB, VIEWER_INSPECTOR))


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
