"""Where a cell's ui lands: under the cell's own node in its pane on the viewer.

A program names its ui refs bare. The ``.web`` selector's transform,
:class:`CellRoot`, splices every bare ui chain under the cell's own node in
its pane on the viewer, and :func:`rooted` keeps store chains (and nuspace's
own refs, :class:`~nuspace.web.refs._base.MountedRef`) out of it.

A worker unpickles :class:`CellRoot` and the refs it holds, so this module
imports no web server, at module scope or through anything it imports.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.ui
from nustd.ui.core import Ref, SectionRef

from ..refs._base import MountedRef


if TYPE_CHECKING:
    from nu.domains.shape import StructuredRef


__all__ = ["CELLS", "CellRoot", "cell_ui", "cells_ui", "rooted"]


#: The segment cells' nodes sit under, one level below the viewer:
#: ``viewer/cells/<pane>/<cell>``. The browser's spelling (``pkgs/ts/nuspace-ui/src/plane/cell/address.ts``):
#: moving it here without moving it there breaks drawing.
CELLS = "cells"


def rooted(ref: StructuredRef) -> bool:
    """Whether a chain is left where it is by :class:`CellRoot`.

    A chain that is not a ui chain named its own root (the store, most of
    all). A ui chain rooted on a :class:`MountedRef` named a nuspace region out
    loud, which is how one cell reaches another's ui.
    """
    return not isinstance(ref, Ref) or isinstance(ref, MountedRef)


def cells_ui(viewer: Ref, pane: nu.StrArg) -> SectionRef:
    """Every drawn cell's node of one pane under ``viewer``, as one ref: the plane, as that pane drew it.

    ``viewer/cells/<pane>``: under the pane, so two panes on one plane never
    draw over each other. Erasing it takes the pane's cells off screen in
    one frame.
    """
    return SectionRef(
        pane,
        section_cls=nustd.ui.Column,
        parent_ref=SectionRef(CELLS, section_cls=nustd.ui.Column, parent_ref=viewer),
    )


def cell_ui(viewer: Ref, pane: nu.StrArg, cell: nu.StrArg) -> SectionRef:
    """One cell's own node in one pane under ``viewer``: a Column with no gap.

    ``viewer/cells/<pane>/<cell>``. It holds what the program draws, one
    ref under another, and adds no spacing of its own: a program that wants
    air between its refs draws its own Column (or Container) around them.

    Args:
        viewer: The ref cells are drawn on, bound to its place on the shell.
        pane: The pane id the run draws in (``env["web"]["pane"]``).
        cell: The cell id, any ``StrArg`` (eg ``Here.cell``).
    """
    return SectionRef(
        cell, section_cls=nustd.ui.Column, parent_ref=cells_ui(viewer, pane), props={"gap": 0}
    )


class CellRoot:
    """Splice a program's bare ui chains under its cell's node in its pane on ``viewer``.

    A ``nu.Transform``: the ``.web`` selector applies it where the program
    loads.

    Args:
        viewer: The ref cells are drawn on.
        pane: The pane id the run draws in.
        cell: The cell id, as whatever the worker binds it to.
    """

    __slots__ = ("_under",)

    def __init__(self, viewer: Ref, pane: nu.StrArg, cell: nu.StrArg) -> None:
        self._under = cell_ui(viewer, pane, cell)

    def __call__(self, term: nu.Nu) -> nu.Nu:
        """The term, every bare ui chain landing under the cell."""
        return nu.shape.reroot(term, self._under, rooted=rooted)
