"""The frame: what a browser tab holds before any plane is drawn.

:class:`Shell` is the top of the tree and its class body is the two regions,
the sidebar and the viewer, plus the tab's toaster and its desks node (the
desks and roles it keeps, :mod:`.desks`). A ref's wire address is
its chain and only its chain, so ``Shell.viewer`` resolves at
``("viewer",)`` and a cell drawn on it lands two levels below.

There is no route slot. What a tab has open lives in the store
(``Conn.connections[sid].order`` and each pane's params), written by the
device from the viewer's ``planes.open``, which the browser sends one way;
nothing reads them off the browser.

:class:`Boot` seeds one tab: its slots, as the shell declares them. The
shell is a static class, because a worker unpickles cell chains rooted on
it, so what varies per space (the viewer's ``/`` menu, the sidebar's
registered Planes) is no prop of a slot: the device writes it after the
boot, from the listing the store holds (:func:`~nuspace.web.server.device.listing_feed`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
from nu.engine.structure import Declared
from nu.lang import Command
from nuspace.web.ui.desks.ref import DesksRef
from nuspace.web.ui.sidebar.ref import SidebarRef
from nuspace.web.ui.toaster import ToastRef
from nuspace.web.ui.viewer.ref import ViewerRef
from nustd.ui.core import boot_chains
from nustd.ui.core.protocol import OP_INIT, OP_REMOVE, Frame
from nustd.ui.core.session import Session


if TYPE_CHECKING:
    from collections.abc import Callable

    from nu.lang.runtime import Runtime


__all__ = ["Boot", "Shell"]


class Boot(Command):
    """Seed one browser's tree: clear it, then one ``init`` per slot.

    Runs with one connection's session bound, so it reaches that tab alone.
    The clearing ``remove`` goes first because a reconnect is a fresh session
    while the browser still holds every node of the last one.

    Args:
        shape_cls: The shell whose slots seed the tree.
    """

    # A Command names a slot it writes through. What this one moves is a
    # browser's tree, which no Nu ref addresses: the declaration is for the
    # law and there is nothing behind it.
    _mutates = Declared(value=frozenset({0}), name="mutates")
    _requires_async = Declared(value=True, name="requires_async")

    def __init__(self, shape_cls: type[nu.Shape]) -> None:
        super().__init__()
        self.shape_cls = shape_cls

    def _compile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        def thunk(rt: Runtime) -> None:
            msg = "The web device is async only; use nu.arun"
            raise RuntimeError(msg)

        return thunk

    def _acompile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        chains = list(boot_chains((), self.shape_cls))

        async def athunk(rt: Runtime) -> None:
            session = rt.ctx.get(Session)
            await session.send(Frame(OP_REMOVE))
            for chain in chains:
                await session.send(Frame(OP_INIT, ref=[seg for seg, _, _ in chain], chain=chain))

        return athunk


class Shell(nu.Shape):
    """The top of one browser tab: the sidebar, the viewer, the toaster failures show on, the desks."""

    sidebar = SidebarRef.slot()
    viewer = ViewerRef.slot()
    toast = ToastRef.slot()
    desks = DesksRef.slot()

    @classmethod
    def boot(cls) -> Boot:
        """This shell's slots as the batch that seeds a tab. Its menus are written after it."""
        return Boot(cls)
