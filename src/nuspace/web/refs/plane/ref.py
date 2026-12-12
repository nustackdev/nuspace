"""The PlaneRef, every mixin on one class, and where a plane's prog finds its own.

One wire type, so one class: which capabilities a plane uses is said at run
time, in ``caps``, never by a class per plane.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
from nuspace.web.refs.shell import Shell
from nuspace.web.refs.slot import slot_ui

from .base import PlaneBase
from .mixins import Edit, Layout, List, Screen, Scrollbar, Tail


if TYPE_CHECKING:
    from nu.lang import StrArg
    from nustd.ui.core import Ref


__all__ = ["PlaneRef", "here", "plane_ref"]


class PlaneRef(List, Layout, Tail, Edit, Scrollbar, Screen, PlaneBase):
    """A plane's ui, driven by its prog: protocol 1, every mixin."""


def plane_ref(shell: Ref, slot: StrArg, plane: StrArg) -> PlaneRef:
    """The PlaneRef of ``plane`` in ``slot`` under ``shell``: ``shell/ui/<slot>/<plane>``."""
    return PlaneRef(plane, parent_ref=slot_ui(shell, slot))


def here() -> PlaneRef:
    """The running plane's own PlaneRef, in the slot its run draws in.

    The slot is the run's ``env["web"]["slot"]`` and the plane is the node
    running, both read where the prog runs, never baked into it: one built
    prog serves every slot. A run on no tab reads ``""`` for the slot, and
    its writes find no session (the ``.web`` selector binds one only for a
    run on a tab).

    Raises:
        LookupError: Read outside a run, where no ``Here`` is bound.
    """
    # Here, not at the top: the kernel's Here pulls in the core ops, which
    # the protocol modules never need to import.
    from nuspace.kernel.here import Here, here_id

    web = nu.Dict(nu.Dict(Here.env).get_item("web", {}))
    return plane_ref(Shell.shell, nu.Str(web.get_item("slot", "")), here_id())
