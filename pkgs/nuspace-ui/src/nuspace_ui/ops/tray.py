"""One tab's tray, driven from anywhere: :func:`tray`.

The tray's state stays the browser's; the server and agents only ask
(:mod:`nuspace.web.refs.tray`). An ask is a Conn write, so a program in any
process reaches a tab with no session of its own: it lands in the tab's
queue (``Conn.connections[sid].tray``) and the tab's tray driver sends it
and takes it off. One tab at a time: there is no broadcast::

    import nuspace.web as web

    nuspace.atomic(web.tray(sid).open(plane, "side"))
    nuspace.atomic(web.tray(sid).close(plane))

Every op is a bare term the caller brackets. Safe for a worker to import.
"""

from __future__ import annotations

import nu
from nuspace.errors import Missing, Refused
from nuspace.utils import MintId

from ..refs.tray import MODES
from ..shapes import Conn


__all__ = ["Tray", "tray"]


class Tray:
    """The tray of tab ``sid``, as ops that queue its commands.

    Args:
        sid: The tab, any ``StrArg``.
    """

    __slots__ = ("sid",)

    def __init__(self, sid: nu.StrArg) -> None:
        self.sid = sid

    def _queued(self, command: nu.Dict) -> nu.Nu:
        tabs = Conn.connections
        known = nu.Ensure(tabs.contains(self.sid), "no tab ", self.sid, exc_cls=Missing)
        return known >> tabs[self.sid].tray.set_item(MintId("tc"), command)

    def open(self, plane: nu.StrArg, mode: nu.StrArg = "") -> nu.Nu:
        """Put ``plane`` in the tab's tray, switched to ``mode`` when given. Cost: O(1), 1 key.

        Raises:
            Missing: No tab with that id.
            Refused: ``mode`` is none of :data:`~nuspace.web.refs.tray.MODES`.
        """
        known = nu.List.of("", *MODES).contains(mode)
        why = f"a tray mode is one of {', '.join(MODES)}, not "
        checked = nu.Ensure(known, why, mode, exc_cls=Refused)
        return checked >> self._queued(nu.Dict.of(op="open", plane=plane, mode=mode))

    def close(self, plane: nu.StrArg) -> nu.Nu:
        """Close ``plane``'s tray in the tab. Cost: O(1), 1 key.

        Raises:
            Missing: No tab with that id.
        """
        return self._queued(nu.Dict.of(op="close", plane=plane, mode=""))


def tray(sid: nu.StrArg) -> Tray:
    """The tray of tab ``sid``: its ops queue commands the tab's tray driver sends."""
    return Tray(sid)
