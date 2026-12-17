"""The PlaneRef: one leaf, one facet per category, and where a plane's prog finds its own.

One wire type, so one class: which categories a plane uses is said by its
first paint (each facet's ``enable``), never by a class per plane.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

import nu
from nuspace.web.refs._base import MountedRef
from nuspace.web.refs.shell import Shell
from nuspace.web.refs.slot import run_ui
from nustd.ui.core import Emits, Readable, Write

from .arrangement import Arrangement
from .membership import Membership
from .view import View
from .viewport import Viewport


if TYPE_CHECKING:
    from nu.lang import Nu, StrArg
    from nustd.ui.core import Ref


__all__ = ["PROTOCOL", "PROTOCOL_PROP", "PlaneRef", "here", "plane_ref"]


#: The protocol major this build speaks. The browser draws its ``protocol``
#: fallback for a major it does not know, never a guess.
PROTOCOL = 3

#: The base prop that carries :data:`PROTOCOL`.
PROTOCOL_PROP = "protocol"


class PlaneRef(Readable, Emits, MountedRef):
    """A plane's ui, driven by its prog: protocol 3, a facet per category.

    A leaf: the cells it shows draw at their own paths beside it
    (``shell/ui/<slot>/<run>/<cell>``), never under it. Rooted on the shell, a
    mounted ref, so no selector's reroot moves it. The device writes
    ``shell/slots/<slot>``, only the plane's prog writes this node.
    """

    _wire_type: ClassVar[str] = "Plane"
    _leaf: ClassVar[bool] = True

    @property
    def arrangement(self) -> Arrangement:
        """How the cells sit: List or Layout."""
        return Arrangement(self)

    @property
    def membership(self) -> Membership:
        """Which cells the plane holds: add and remove."""
        return Membership(self)

    @property
    def viewport(self) -> Viewport:
        """The scroll and the size on screen."""
        return Viewport(self)

    @property
    def view(self) -> View:
        """Width, frame and gutter."""
        return View(self)

    def paint_protocol(self) -> Nu:
        """The first paint's base: :data:`PROTOCOL`."""
        return Write(self, nu.Dict.of(**{PROTOCOL_PROP: PROTOCOL}))


def plane_ref(shell: Ref, slot: StrArg, run: StrArg, plane: StrArg) -> PlaneRef:
    """The PlaneRef of ``plane`` in ``slot``'s run ``run`` under ``shell``: ``shell/ui/<slot>/<run>/<plane>``."""
    return PlaneRef(plane, parent_ref=run_ui(shell, slot, run))


def here() -> PlaneRef:
    """The running plane's own PlaneRef, in the slot and run it draws in.

    The slot is the run's ``env["web"]["slot"]``, the run the slot's
    top-level Run (:func:`~nuspace.web.tab.rooting.drawing_run`) and the
    plane the node running, all read where the prog runs, never baked
    into it: one built prog serves every slot. A run on no tab reads ``""`` for the slot, and
    its writes find no session (the ``.web`` selector binds one only for a
    run on a tab).

    Raises:
        LookupError: Read outside a run, where no ``Here`` is bound.
    """
    # Here, not at the top: the kernel's Here pulls in the core ops, which
    # the protocol modules never need to import.
    from nuspace.kernel.here import Here, here_id
    from nuspace.web.tab.rooting import drawing_run

    web = nu.Dict(nu.Dict(Here.env).get_item("web", {}))
    return plane_ref(Shell.shell, nu.Str(web.get_item("slot", "")), drawing_run(), here_id())
