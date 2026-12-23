"""Where a cell's ui lands: under the cell's own node in its slot's run on the shell.

Everything a run draws in a slot lives at ``shell/ui/<slot>/<run>``: the
plane's PlaneRef at ``<plane>``, each cell's ui at ``<cell>``. Ids are
unique across the space, so a plane id never collides with a cell id under
one run. Under the slot, not the plane: each slot owns its run, so two
slots on one plane draw apart. Under the run: a restarted slot draws its
new run apart from the old one's late frames, and the browser shows the
run the slot names (``set_run``).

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
from ..refs.slot import UI, run_ui, slot_ui


if TYPE_CHECKING:
    from nu.domains.shape import StructuredRef


__all__ = ["UI", "CellRoot", "cell_ui", "rooted", "run_ui", "slot_ui"]


def rooted(ref: StructuredRef) -> bool:
    """Whether a chain is left where it is by :class:`CellRoot`.

    A chain that is not a ui chain named its own root (the store, most of
    all). A ui chain rooted on a :class:`MountedRef` named a nuspace region out
    loud, which is how one cell reaches another's ui.
    """
    return not isinstance(ref, Ref) or isinstance(ref, MountedRef)


def cell_ui(shell: Ref, slot: nu.StrArg, run: nu.StrArg, cell: nu.StrArg) -> SectionRef:
    """One cell's own node in one slot's run under ``shell``: a Column with no gap.

    ``shell/ui/<slot>/<run>/<cell>``. It holds what the program draws, one
    ref under another, and adds no spacing of its own: a program that wants
    air between its refs draws its own Column (or Container) around them.

    Args:
        shell: The shell's ref, bound to its place on the tab.
        slot: The slot id the run draws in (``env["web"]["slot"]``).
        run: The run drawing (``Here.run``).
        cell: The cell id, any ``StrArg`` (eg ``Here.cell``).
    """
    return SectionRef(
        cell, section_cls=nustd.ui.Column, parent_ref=run_ui(shell, slot, run), props={"gap": 0}
    )


class CellRoot:
    """Splice a program's bare ui chains under its cell's node in its slot's run on ``shell``.

    A ``nu.Transform``: the ``.web`` selector applies it where the program
    loads.

    Args:
        shell: The shell's ref.
        slot: The slot id the run draws in.
        run: The run drawing.
        cell: The cell id, as whatever the worker binds it to.
    """

    __slots__ = ("_under",)

    def __init__(self, shell: Ref, slot: nu.StrArg, run: nu.StrArg, cell: nu.StrArg) -> None:
        self._under = cell_ui(shell, slot, run, cell)

    def __call__(self, term: nu.Nu) -> nu.Nu:
        """The term, every bare ui chain landing under the cell."""
        return nu.shape.reroot(term, self._under, rooted=rooted)
