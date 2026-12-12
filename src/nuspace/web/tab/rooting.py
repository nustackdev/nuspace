"""Where a cell's ui lands: under the cell's own node in its slot on the shell.

Everything a slot draws lives at ``shell/ui/<slot>``: the plane's PlaneRef
at ``<plane>``, each cell's ui at ``<cell>``. Ids are unique across the
space, so a plane id never collides with a cell id under one slot. Under the
slot, not the plane: each slot owns its run, so two slots on one plane draw
apart.

A program names its ui refs bare. The ``.web`` selector's transform,
:class:`CellRoot`, splices every bare ui chain under the cell's own node in
its slot, and :func:`rooted` keeps store chains (and nuspace's own refs,
:class:`~nuspace.web.refs._base.MountedRef`) out of it.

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


__all__ = ["UI", "CellRoot", "cell_ui", "rooted", "slot_ui"]


#: The segment what slots draw sits under, one level below the shell:
#: ``shell/ui/<slot>/<id>``. The browser's spelling (``pkgs/ts/nuspace-ui/src/slot/address.ts``):
#: moving it here without moving it there breaks drawing.
UI = "ui"


def rooted(ref: StructuredRef) -> bool:
    """Whether a chain is left where it is by :class:`CellRoot`.

    A chain that is not a ui chain named its own root (the store, most of
    all). A ui chain rooted on a :class:`MountedRef` named a nuspace region out
    loud, which is how one cell reaches another's ui.
    """
    return not isinstance(ref, Ref) or isinstance(ref, MountedRef)


def slot_ui(shell: Ref, slot: nu.StrArg) -> SectionRef:
    """Everything one slot draws under ``shell``, as one ref: ``shell/ui/<slot>``.

    Erasing it takes the slot's drawing off screen in one frame.
    """
    return SectionRef(
        slot,
        section_cls=nustd.ui.Column,
        parent_ref=SectionRef(UI, section_cls=nustd.ui.Column, parent_ref=shell),
    )


def cell_ui(shell: Ref, slot: nu.StrArg, cell: nu.StrArg) -> SectionRef:
    """One cell's own node in one slot under ``shell``: a Column with no gap.

    ``shell/ui/<slot>/<cell>``. It holds what the program draws, one ref
    under another, and adds no spacing of its own: a program that wants air
    between its refs draws its own Column (or Container) around them.

    Args:
        shell: The shell's ref, bound to its place on the tab.
        slot: The slot id the run draws in (``env["web"]["slot"]``).
        cell: The cell id, any ``StrArg`` (eg ``Here.cell``).
    """
    return SectionRef(
        cell, section_cls=nustd.ui.Column, parent_ref=slot_ui(shell, slot), props={"gap": 0}
    )


class CellRoot:
    """Splice a program's bare ui chains under its cell's node in its slot on ``shell``.

    A ``nu.Transform``: the ``.web`` selector applies it where the program
    loads.

    Args:
        shell: The shell's ref.
        slot: The slot id the run draws in.
        cell: The cell id, as whatever the worker binds it to.
    """

    __slots__ = ("_under",)

    def __init__(self, shell: Ref, slot: nu.StrArg, cell: nu.StrArg) -> None:
        self._under = cell_ui(shell, slot, cell)

    def __call__(self, term: nu.Nu) -> nu.Nu:
        """The term, every bare ui chain landing under the cell."""
        return nu.shape.reroot(term, self._under, rooted=rooted)
