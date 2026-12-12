"""The Slot node: one open slot, at ``shell/slots/<slot>``. The device writes it, nothing else.

It holds what the device knows of the slot and the plane never says:

- ``set_slot {plane, trail}``: the plane it shows and the planes above it by
  id, top first. Their names, titles and icons ride the space store
  (:mod:`.space`), fed beside it.
- ``set_fallback {reason, error}``, or ``null`` once there is none: why the
  slot shows no plane body (:data:`FALLBACKS`). A broken plane is never a
  blank slot.
- ``set_explorer {info}``: the explorer's facts while the slot's viewer is
  the explorer (:mod:`.explorer`).

The browser keeps its editor state (caret, selection) on this node too, so a
run restart, which redraws the PlaneRef, keeps it. The node comes with its
first write and goes with the device's erase when the slot closes.

What the slot draws lives beside it, under ``shell/ui/<slot>``
(:mod:`nuspace.web.tab.rooting`): the PlaneRef at ``<plane>``, each cell's UI
at ``<cell>``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

import nustd.ui
from nuspace.web.refs._base import MountedRef, write
from nustd.ui.core import SectionRef

from .explorer import set_explorer


if TYPE_CHECKING:
    from nu.lang import DictArg, ListArg, Nu, StrArg
    from nustd.ui.core import Ref


__all__ = [
    "FALLBACKS",
    "FALLBACK_ABSENT",
    "FALLBACK_FAILED",
    "FALLBACK_PROTOCOL",
    "FALLBACK_SILENT",
    "SLOTS",
    "UI",
    "SlotRef",
    "SlotsRef",
    "clear_fallback",
    "set_fallback",
    "set_slot",
    "slot_ref",
    "slot_ui",
]


#: The segment every Slot node hangs under, below the shell: ``shell/slots/<slot>``.
#: The browser's spelling is ``slot/address.ts``.
SLOTS = "slots"

#: The segment what slots draw sits under, beside the Slot nodes:
#: ``shell/ui/<slot>/<id>``. The browser's spelling is ``slot/address.ts``.
UI = "ui"

#: No plane by that id, or a removed one.
FALLBACK_ABSENT = "absent"

#: The slot's run ended failed: the error shows in place.
FALLBACK_FAILED = "failed"

#: The run is live and no PlaneRef came: its prog draws nothing (an older
#: prog). The browser's own to say: whether a PlaneRef landed is its tree's.
FALLBACK_SILENT = "silent"

#: The PlaneRef speaks a protocol this browser cannot read. The browser's own to say.
FALLBACK_PROTOCOL = "protocol"

#: Why a slot shows no plane body. The browser's contract (``slot/state.ts``).
FALLBACKS = (FALLBACK_ABSENT, FALLBACK_FAILED, FALLBACK_SILENT, FALLBACK_PROTOCOL)


def set_slot(slot: Ref, plane: StrArg, trail: ListArg[str]) -> Nu:
    """Say which plane the slot shows, and the planes above it by id, top first."""
    return write(slot, "set_slot", plane=plane, trail=trail)


def set_fallback(slot: Ref, reason: StrArg, error: StrArg) -> Nu:
    """Say why the slot shows no plane body: one of :data:`FALLBACKS`, with the error for ``failed``."""
    return write(slot, "set_fallback", reason=reason, error=error)


def clear_fallback(slot: Ref) -> Nu:
    """Say the slot shows its plane body: no fallback."""
    return write(slot, "set_fallback", fallback=None)


class SlotsRef(MountedRef):
    """The level every Slot node hangs under. Holds nothing, draws nothing."""

    _wire_type: ClassVar[str] = "SlotsRef"


class SlotRef(MountedRef):
    """One open slot's device data, as one browser node."""

    _wire_type: ClassVar[str] = "SlotRef"

    def set_slot(self, plane: StrArg, trail: ListArg[str]) -> Nu:
        """Say which plane the slot shows, and its trail."""
        return set_slot(self, plane, trail)

    def set_fallback(self, reason: StrArg, error: StrArg) -> Nu:
        """Say why the slot shows no plane body."""
        return set_fallback(self, reason, error)

    def clear_fallback(self) -> Nu:
        """Say the slot shows its plane body."""
        return clear_fallback(self)

    def set_explorer(self, info: DictArg) -> Nu:
        """Hand the explorer its facts."""
        return set_explorer(self, info)


def slot_ref(shell: Ref, slot: StrArg) -> SlotRef:
    """The Slot node of ``slot`` under ``shell``: ``shell/slots/<slot>``.

    Args:
        shell: The shell's ref, bound to its place on the tab.
        slot: The slot id, any ``StrArg``.
    """
    return SlotRef(slot, parent_ref=SlotsRef(SLOTS, parent_ref=shell))


def slot_ui(shell: Ref, slot: StrArg) -> SectionRef:
    """Everything one slot draws under ``shell``, as one ref: ``shell/ui/<slot>``.

    The plane's PlaneRef sits at ``<plane>`` in it, each cell's ui at
    ``<cell>``. Erasing it takes the slot's drawing off screen in one frame.
    """
    return SectionRef(
        slot,
        section_cls=nustd.ui.Column,
        parent_ref=SectionRef(UI, section_cls=nustd.ui.Column, parent_ref=shell),
    )
