"""PlaneRef: a plane's ui, the one ref a prog drives. Protocol only.

A plane is a node whose prog draws its ui through a PlaneRef, exactly as a
cell's prog draws the cell's. Its slot (:mod:`..slot`) carries the header
and fallback the device feeds; the body is the prog's. nuverse's ``plane``
module holds the driver halves and imports this package without the device.

- :mod:`.base`: :class:`PlaneBase` (wire type ``Plane``, the first paint,
  the kept props and their ``prop`` event), the protocol's names.
- :mod:`.mixins`: ``List``, ``Layout``, ``Tail``, ``Edit``, ``Scrollbar``,
  ``Screen``, the UI half of each capability.
- :mod:`.ref`: :class:`PlaneRef`, all of them on one class, and
  :func:`here`, the running plane's own.
- :mod:`.layout`: the Layout rows' shape and its check, pure.

Wire only: props, events, commands, reads and the protocol's names. Where
and how a prog keeps anything (its State) is the prog's, never declared
here. Imports ``nu``, ``nustd``, the other refs and nuspace's worker safe
utils: no op, no driver, no device.
"""

from .base import (
    CAP_EDIT,
    CAP_LAYOUT,
    CAP_LIST,
    CAP_SCREEN,
    CAP_SCROLLBAR,
    CAP_TAIL,
    CAPS,
    EVENT_ADD,
    EVENT_LAYOUT,
    EVENT_NEAR_START,
    EVENT_PROP,
    EVENT_SCROLL,
    EVENT_SIZE,
    EVENTS,
    FRAME,
    FRAMES,
    KEPT,
    PROTOCOL,
    WIDTH,
    WIDTHS,
    PlaneBase,
)
from .layout import KIND_CELL, KIND_STRIP, RowsProblem, rows_problem
from .mixins import (
    FOLLOW_BOTTOM,
    FOLLOW_NONE,
    FOLLOWS,
    SCROLL_BOTTOM,
    SCROLL_CELL,
    SCROLL_TOP,
    Created,
    Edit,
    Follow,
    Layout,
    List,
    Screen,
    Scrollbar,
    ScrollTo,
    Tail,
)
from .ref import PlaneRef, here, plane_ref


__all__ = [
    "CAPS",
    "CAP_EDIT",
    "CAP_LAYOUT",
    "CAP_LIST",
    "CAP_SCREEN",
    "CAP_SCROLLBAR",
    "CAP_TAIL",
    "EVENTS",
    "EVENT_ADD",
    "EVENT_LAYOUT",
    "EVENT_NEAR_START",
    "EVENT_PROP",
    "EVENT_SCROLL",
    "EVENT_SIZE",
    "FOLLOWS",
    "FOLLOW_BOTTOM",
    "FOLLOW_NONE",
    "FRAME",
    "FRAMES",
    "KEPT",
    "KIND_CELL",
    "KIND_STRIP",
    "PROTOCOL",
    "SCROLL_BOTTOM",
    "SCROLL_CELL",
    "SCROLL_TOP",
    "WIDTH",
    "WIDTHS",
    "Created",
    "Edit",
    "Follow",
    "Layout",
    "List",
    "PlaneBase",
    "PlaneRef",
    "RowsProblem",
    "Screen",
    "ScrollTo",
    "Scrollbar",
    "Tail",
    "here",
    "plane_ref",
    "rows_problem",
]
