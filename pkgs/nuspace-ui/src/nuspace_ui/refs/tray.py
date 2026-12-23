"""TrayRef: commands into one tab's tray. The tray's state stays the browser's.

The browser keeps which planes sit in the tray and how it shows
(localStorage, per device); the server, or an agent through it, only asks.
``open {plane, mode}`` puts a plane in the tray as "Open in tray" would and
switches the tray to ``mode`` when it names one (:data:`MODES`, ``""`` for
as it is); ``close {plane}`` closes its tray quietly. Commands, never
props: nothing stays on the node.

Python reaches one tab's tray through the store
(:func:`nuspace.web.tray`), and the tab's tray driver sends what was asked.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from nuspace.web.refs._base import MountedRef
from nustd.ui.core import Send


if TYPE_CHECKING:
    from nu.lang import Nu, StrArg


__all__ = ["MODES", "Close", "Open", "TrayRef"]


#: How a tray shows. The browser's contract (the kit's ``TrayMode``).
MODES = ("bottom", "side", "free")


class Open(Send):
    """Put ``plane`` in the tray, switched to ``mode`` when it names one. Ships ``open``."""

    _payload_fields = ("plane", "mode")


class Close(Send):
    """Close ``plane``'s tray. Ships ``close``."""

    _payload_fields = ("plane",)


class TrayRef(MountedRef):
    """One tab's tray, as a node that takes commands and draws nothing."""

    _wire_type: ClassVar[str] = "TrayRef"

    def open(self, plane: StrArg, mode: StrArg = "") -> Nu:
        """Put ``plane`` in the tray, in ``mode`` when given."""
        return Open(self, plane, mode)

    def close(self, plane: StrArg) -> Nu:
        """Close ``plane``'s tray."""
        return Close(self, plane)
