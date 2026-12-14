"""PlaneRef: a plane's ui, the one ref a plane's prog drives. Protocol 3, protocol only.

A plane is a node whose prog draws its ui through a PlaneRef, exactly as a
cell's prog draws the cell's. Its slot (:mod:`..slot`) carries the header
and fallback the device feeds; the body is the prog's. nuverse's ``plane``
module holds the mixins, their State and the executors, and imports this
package without the device.

Every wire name is ``<category>.<member>``, and each category is a facet on
the ref, its names next to it:

- :mod:`.arrangement`: List or Layout, ``ref.arrangement``.
- :mod:`.membership`: add and remove, ``ref.membership``.
- :mod:`.viewport`: scroll and screen, ``ref.viewport``.
- :mod:`.view`: width, frame, gutter, ``ref.view``.
- :mod:`.rows`: the Layout rows' shape and its check, pure.
- :mod:`.ref`: :class:`PlaneRef`, :func:`here`, the protocol major.

Wire only: no State, no behaviour. Imports ``nu``, ``nustd``, the other
refs and nuspace's worker safe utils: no op, no driver, no device.
"""

from . import arrangement, membership, view, viewport
from .arrangement import Arrangement
from .membership import Added, Membership
from .ref import PROTOCOL, PROTOCOL_PROP, PlaneRef, here, plane_ref
from .rows import KIND_CELL, KIND_STRIP, RowsProblem, rows_problem
from .view import View
from .viewport import Follow, ScrollTo, Viewport


#: The Arrangement wire names.
ARRANGEMENT = arrangement.NAMES

#: The Membership wire names.
MEMBERSHIP = membership.NAMES

#: The Viewport wire names.
VIEWPORT = viewport.NAMES

#: The View wire names.
VIEW = view.NAMES


__all__ = [
    "ARRANGEMENT",
    "KIND_CELL",
    "KIND_STRIP",
    "MEMBERSHIP",
    "PROTOCOL",
    "PROTOCOL_PROP",
    "VIEW",
    "VIEWPORT",
    "Added",
    "Arrangement",
    "Follow",
    "Membership",
    "PlaneRef",
    "RowsProblem",
    "ScrollTo",
    "View",
    "Viewport",
    "arrangement",
    "here",
    "membership",
    "plane_ref",
    "rows_problem",
    "view",
    "viewport",
]
