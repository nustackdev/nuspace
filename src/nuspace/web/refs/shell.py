"""The frame: what a browser tab holds before any plane is drawn.

:class:`Shell` is the top of the tree and its class body is the tab's
nodes, each at its own one segment path::

    sidebar   SidebarRef   the planes tree's folds, the ``+`` popup
    desks     DesksRef     desks and roles
    toast     ToastRef     failures and create answers
    tray      TrayRef      commands into the tray
    space     SpaceRef     the core ops and the browser's space store
    shell     ShellRef     the slots, ``slots.open``, URLs, the ``/`` menu

:class:`ShellRef` holds the slots: each one's device data at
``shell/slots/<slot>`` (:mod:`.slot`), what it draws at ``shell/ui/<slot>``
(:mod:`nuspace.web.tab.rooting`). There is no route slot. What a tab has
open lives in the store (``Conn.connections[sid].order`` and each slot's
record), written by the device from ``slots.open``, which the browser sends
one way; nothing reads it off the browser.

**Events**, nustd style, ``{event, ...fields}`` on the shell's own path:

- ``slots.open {slots: [{slot, plane, params, viewer}]}``: the full ordered
  list of open slots, every time, not a delta. ``viewer`` is the slot's
  override, ``""`` for the rule.
- ``url.resolve {url}``: a ``/c/`` URL to be told the plane it names,
  answered once with ``set_resolved``.
- ``slot.restart {slot}``: run the slot's plane again, a new run.
- ``slot.shown {slot, plane, show, hide}``: the ids the slot started and
  stopped showing of ``plane`` since the last one, one CellFrame each. A
  change, never the whole list; an id both shown and hidden in one flush
  is in neither. One ordered stream, so a hide never overtakes its show.
  A new session resends every mounted id as ``show``.
- ``explorer.page {slot}``: the explorer in the slot shows a page more
  cards.

**Writes**, on the shell's own path, tagged with an ``op`` key:
``set_cell_specs`` (the ``/`` menu, as the tab opens and after every
rescan) and ``set_resolved``.

:class:`Boot` seeds one tab: its slots, as the shell declares them. The
shell is a static class, because a worker unpickles cell chains rooted on
it, so what varies per space (the ``/`` menu, the sidebar's registered
Planes) is no prop of a slot: the device writes it after the boot, from the
listing the store holds (:func:`~nuspace.web.drivers.shell.listing_feed`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from typing_extensions import Self

import nu
from nu.engine.structure import Declared
from nu.lang import Command
from nuspace.web.refs._base import MountedRef, write
from nuspace.web.refs.desks import DesksRef
from nuspace.web.refs.sidebar import SidebarRef
from nuspace.web.refs.space import SpaceRef
from nuspace.web.refs.toast import ToastRef
from nuspace.web.refs.tray import TrayRef
from nustd.ui.core import Changed, boot_chains
from nustd.ui.core.protocol import OP_INIT, OP_REMOVE, Frame
from nustd.ui.core.session import Session


if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

    from nu.lang import ListArg, Nu, StrArg
    from nu.lang.runtime import Runtime
    from nustd.ui.core import Ref


__all__ = [
    "SHELL_EVENTS",
    "Boot",
    "Shell",
    "ShellRef",
    "set_cell_specs",
    "set_resolved",
]


#: Every event ShellRef sends.
SHELL_EVENTS = ("slots.open", "url.resolve", "slot.restart", "slot.shown", "explorer.page")


def set_cell_specs(shell: Ref, entries: ListArg[dict]) -> Nu:
    """Replace the ``/`` menu: ``{name, label, group, icon, description, tags}`` in registry order."""
    return write(shell, "set_cell_specs", cell_specs=entries)


def set_resolved(shell: Ref, url: StrArg, id: StrArg) -> Nu:
    """Answer a ``url.resolve``: the id ``url`` names, ``""`` for nothing. ``url`` echoed for the match."""
    return write(shell, "set_resolved", url=url, id=id)


class ShellRef(MountedRef):
    """The slots of one tab, the ``/`` menu and URL answers, as one browser node."""

    _wire_type: ClassVar[str] = "ShellRef"

    @classmethod
    def slot(cls, *, cell_specs: Sequence[Mapping[str, object]] = ()) -> Self:
        """Mount the shell, seeded with a ``/`` menu (the device writes the listing's after boot)."""
        return super().slot(cell_specs=[dict(s) for s in cell_specs])

    def on(self, event: str) -> Changed:
        """Every ``event`` the browser sends: one of :data:`SHELL_EVENTS`.

        Raises:
            ValueError: ``event`` is none of them.
        """
        if event not in SHELL_EVENTS:
            msg = f"ShellRef sends no {event!r}; its events are {', '.join(SHELL_EVENTS)}"
            raise ValueError(msg)
        return Changed(self, event)

    def set_cell_specs(self, entries: ListArg[dict]) -> Nu:
        """Replace the ``/`` menu."""
        return set_cell_specs(self, entries)

    def set_resolved(self, url: StrArg, id: StrArg) -> Nu:
        """Answer a ``url.resolve``."""
        return set_resolved(self, url, id)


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
    """The top of one browser tab: every node the device mounts, each at its own path."""

    sidebar = SidebarRef.slot()
    desks = DesksRef.slot()
    toast = ToastRef.slot()
    tray = TrayRef.slot()
    space = SpaceRef.slot()
    shell = ShellRef.slot()

    @classmethod
    def boot(cls) -> Boot:
        """This shell's slots as the batch that seeds a tab. Its menus are written after it."""
        return Boot(cls)
