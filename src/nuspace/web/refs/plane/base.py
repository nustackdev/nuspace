"""The PlaneRef's base: its wire type, its kept props and the protocol's names.

A plane draws itself: its prog drives one PlaneRef, a leaf at
``shell/ui/<slot>/<plane>`` (:func:`~.ref.here`), the way a cell's prog
drives the cell's ui. The base carries what every plane has:

- **props**, the prog writes them (a ``write`` frame, a full replace per
  key): ``protocol`` and ``caps`` on first paint (:meth:`PlaneBase.set_caps`),
  then the kept props ``width``, ``frame`` and ``editable``.
- **event** ``prop {name, value}``: a kept prop edited from the plane's menu.
  The prog keeps it and paints it back; the browser never keeps one itself.

Wire only: where and how a prog keeps anything is the prog's, never the
protocol's.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

import nu
from nuspace.web.refs._base import MountedRef
from nustd.ui.core import Changed, Emits, Readable, Write


if TYPE_CHECKING:
    from nu.lang import BoolArg, DictArg, ListArg, Nu, StrArg


__all__ = [
    "CAPS",
    "CAP_EDIT",
    "CAP_LAYOUT",
    "CAP_LIST",
    "CAP_SCREEN",
    "CAP_SCROLLBAR",
    "EVENTS",
    "EVENT_ADD",
    "EVENT_LAYOUT",
    "EVENT_NEAR_END",
    "EVENT_NEAR_START",
    "EVENT_PROP",
    "EVENT_SCROLL",
    "EVENT_SIZE",
    "FRAME",
    "FRAMES",
    "KEPT",
    "PROTOCOL",
    "WIDTH",
    "WIDTHS",
    "PlaneBase",
]


#: The protocol major this build speaks. The browser draws its ``protocol``
#: fallback for a major it does not know, never a guess.
PROTOCOL = 1

#: Core order is what you see; reorder is a SpaceRef ``move``.
CAP_LIST = "list"

#: Rows the prog keeps; reorder, resize and keyboard move come back as one ``layout``.
CAP_LAYOUT = "layout"

#: Membership changes: add, remove, transfer.
CAP_EDIT = "edit"

#: The prog reads and drives the scroll.
CAP_SCROLLBAR = "scrollbar"

#: The prog reads the plane's size on screen.
CAP_SCREEN = "screen"

#: Every capability a prog may name in ``caps``. List or Layout, exactly one.
CAPS = (CAP_LIST, CAP_LAYOUT, CAP_EDIT, CAP_SCROLLBAR, CAP_SCREEN)

#: How wide a plane's content runs in its slot, at most: ``doc`` the reading
#: measure, ``board`` a dashboard's, ``full`` the whole slot.
WIDTHS = ("doc", "board", "full")

#: The width the browser draws when the prog says none.
WIDTH = "doc"

#: How much of the CellFrame shows around each cell: ``full`` its gutter and
#: chrome, ``bare`` the cell's own ui alone.
FRAMES = ("full", "bare")

#: The frame the browser draws when the prog says none.
FRAME = "full"

#: The kept props: what ``prop`` may name. The prog keeps them; the browser draws what it paints.
KEPT = ("width", "frame", "editable")

#: A kept prop edited in the browser: ``{name, value}``.
EVENT_PROP = "prop"

#: Layout: the whole new rows, ``{layout}``.
EVENT_LAYOUT = "layout"

#: List: the first id shown came near the top while ``more_before``.
EVENT_NEAR_START = "near_start"

#: List: the last id shown came near the end while ``more_after``.
EVENT_NEAR_END = "near_end"

#: Edit under Layout: ``{token, at, spec?}``, ``at`` the rows with the token where the cell goes.
EVENT_ADD = "add"

#: Scrollbar: ``{top, height, max}``, throttled by the browser.
EVENT_SCROLL = "scroll"

#: Screen: ``{w, h}``.
EVENT_SIZE = "size"

#: Every event a PlaneRef sends. A prog hears only the ones it listens to.
EVENTS = (
    EVENT_PROP,
    EVENT_LAYOUT,
    EVENT_NEAR_START,
    EVENT_NEAR_END,
    EVENT_ADD,
    EVENT_SCROLL,
    EVENT_SIZE,
)


def _one_of(value: StrArg, choices: tuple[str, ...], what: str) -> Nu:
    """``value`` is one of ``choices``, checked when it runs.

    Raises:
        ValueError: It is not.
    """
    known = nu.List.of(*choices).contains(value)
    return nu.Ensure(
        known, f"a {what} is ", ", ".join(choices), ", not ", value, exc_cls=ValueError
    )


class PlaneBase(Readable, Emits, MountedRef):
    """What every PlaneRef carries: the wire type, the first paint, the kept props and their edits.

    A leaf: the cells it shows draw at their own paths beside it
    (``shell/ui/<slot>/<cell>``), never under it. Rooted on the shell, a
    mounted ref, so no selector's reroot moves it. Two writers share the
    node's slot (the browser's ``shell/ui/<slot>``) and never the node: the
    device writes ``shell/slots/<slot>``, the prog writes this one, and
    neither erases the other's.
    """

    _wire_type: ClassVar[str] = "Plane"
    _leaf: ClassVar[bool] = True

    def set_props(self, props: DictArg) -> Nu:
        """Write props by key, each replaced whole; the ones left out keep their value."""
        return Write(self, props)

    def set_caps(self, caps: ListArg[str]) -> Nu:
        """The first paint: :data:`PROTOCOL` and the capabilities the prog uses, from :data:`CAPS`."""
        return Write(self, nu.Dict.of(protocol=PROTOCOL, caps=caps))

    def set_width(self, width: StrArg) -> Nu:
        """How wide the content runs, one of :data:`WIDTHS`.

        Raises:
            ValueError: When it runs, on any other.
        """
        return _one_of(width, WIDTHS, "width") >> Write(self, nu.Dict.of(width=width))

    def set_frame(self, frame: StrArg) -> Nu:
        """How much frame each cell gets, one of :data:`FRAMES`.

        Raises:
            ValueError: When it runs, on any other.
        """
        return _one_of(frame, FRAMES, "frame") >> Write(self, nu.Dict.of(frame=frame))

    def set_editable(self, editable: BoolArg) -> Nu:
        """The lock: false hides every editing affordance and the mixins stay."""
        return Write(self, nu.Dict.of(editable=editable))

    def on_prop(self) -> Changed:
        """Each kept prop edited in the browser: ``{name, value}``, ``name`` one of :data:`KEPT`."""
        return Changed(self, EVENT_PROP)
