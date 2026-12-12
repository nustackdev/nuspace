"""The small things the shell, the regions and the device are built out of. Helpers, not concepts.

A mark for the refs nuspace mounts on a browser, the two halves idiom the
wire vocabulary is spelled in, where a cell's own ui lands under the viewer,
the arm factory, and the strict readers an arm reads a browser event with.

**The two halves**, stated once so neither region respells them:

- An event rides a path of its own, ``(*<ref>, "ops", <op>)``, so the path is
  the discrimination and a feed binds one arm per op. The op name is one
  segment and keeps its dots: ``planes.open`` is a name, not two levels.
- A write rides the ref's own path, tagged with an ``op`` key in the payload,
  because the browser registers one handler per node and a write to a path
  with no handler is dropped.

**Where a cell's ui lands.** A program names its ui refs bare. The ``.web``
selector's transform, :class:`CellRoot`, splices every bare ui chain under the
cell's own node in its pane on the viewer, and :func:`rooted` keeps store chains (and
nuspace's own refs) out of it.

**A failed interaction toasts.** Every browser event runs under one guard
(:meth:`Arms.event`): a raise is reported on stdout and shown on the tab as
a toast with the error's type and message, and the arm keeps listening.
A malformed event raises like any other failure: the field readers here
are strict.

A worker unpickles :class:`CellRoot` and the refs it holds, so this module
imports no web server, at module scope or through anything it imports.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv
import nustd.ui
from nu.lang import UNSET, Unset
from nuspace.utils.policies import isolated, kept, report
from nustd.ui.core import Changed, Ref, SectionRef, Write

from .interactions import ErrorMessage, ErrorType, EventField


if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from nu.domains.shape import StructuredRef


__all__ = [
    "CELLS",
    "OPS",
    "PANES",
    "Arms",
    "CellRoot",
    "ChannelRef",
    "MountedRef",
    "cell_ui",
    "cells_ui",
    "event",
    "field_dict",
    "field_dicts",
    "field_ids",
    "field_str",
    "placed",
    "rooted",
    "toast",
    "write",
]


#: The segment every event path sits under, so the ops namespace never
#: collides with a write path or a nested field of the ref.
OPS = "ops"

#: The segment cells' nodes sit under, one level below the viewer:
#: ``viewer/cells/<pane>/<cell>``. The browser's spelling (``pkgs/ts/nuspace-ui/src/plane/cell/address.ts``):
#: moving it here without moving it there breaks drawing.
CELLS = "cells"

#: The segment every open pane's node sits under, one level below the viewer:
#: ``viewer/panes/<pane>``. The browser's spelling is
#: ``pkgs/ts/nuspace-ui/src/pane/state.ts``.
PANES = "panes"


class MountedRef(Ref):
    """Base for every ref nuspace itself mounts on a browser. A mark.

    A chain rooted on one of these was put there by nuspace, which is what
    tells it from a cell's own bare chain.
    """


class ChannelRef(MountedRef):
    """One wire path under a ref, and nothing else.

    Only ever subscribed through: nothing reads or writes one, so the browser
    never makes a node for it.
    """


def event(ref: Ref, op: str) -> Changed:
    """Subscribe to ``(*<ref>, "ops", <op>)``."""
    return Changed(ChannelRef(op, parent_ref=ChannelRef(OPS, parent_ref=ref)))


def write(ref: Ref, op: str, **fields: object) -> nu.Nu:
    """One tagged write frame on the ref's own path."""
    return Write(ref, nu.Dict.of(op=op, **fields))


def toast(ref: Ref, kind: nu.StrArg, message: nu.StrArg) -> nu.Nu:
    """Show a toast on the tab: an error's type as its title, its message under it."""
    return write(ref, "show", type=kind, message=message)


# --- Where a cell's ui lands -------------------------------------------------


def rooted(ref: StructuredRef) -> bool:
    """Whether a chain is left where it is by :class:`CellRoot`.

    A chain that is not a ui chain named its own root (the store, most of
    all). A ui chain rooted on a :class:`MountedRef` named a nuspace region out
    loud, which is how one cell reaches another's ui.
    """
    return not isinstance(ref, Ref) or isinstance(ref, MountedRef)


def cells_ui(viewer: Ref, pane: nu.StrArg) -> SectionRef:
    """Every drawn cell's node of one pane under ``viewer``, as one ref: the plane, as that pane drew it.

    ``viewer/cells/<pane>``: under the pane, so two panes on one plane never
    draw over each other. Erasing it takes the pane's cells off screen in
    one frame.
    """
    return SectionRef(
        pane,
        section_cls=nustd.ui.Column,
        parent_ref=SectionRef(CELLS, section_cls=nustd.ui.Column, parent_ref=viewer),
    )


def cell_ui(viewer: Ref, pane: nu.StrArg, cell: nu.StrArg) -> SectionRef:
    """One cell's own node in one pane under ``viewer``: a Column with no gap.

    ``viewer/cells/<pane>/<cell>``. It holds what the program draws, one
    ref under another, and adds no spacing of its own: a program that wants
    air between its refs draws its own Column (or Container) around them.

    Args:
        viewer: The ref cells are drawn on, bound to its place on the shell.
        pane: The pane id the run draws in (``env["web"]["pane"]``).
        cell: The cell id, any ``StrArg`` (eg ``Here.cell``).
    """
    return SectionRef(
        cell, section_cls=nustd.ui.Column, parent_ref=cells_ui(viewer, pane), props={"gap": 0}
    )


class CellRoot:
    """Splice a program's bare ui chains under its cell's node in its pane on ``viewer``.

    A ``nu.Transform``: the ``.web`` selector applies it where the program
    loads.

    Args:
        viewer: The ref cells are drawn on.
        pane: The pane id the run draws in.
        cell: The cell id, as whatever the worker binds it to.
    """

    __slots__ = ("_under",)

    def __init__(self, viewer: Ref, pane: nu.StrArg, cell: nu.StrArg) -> None:
        self._under = cell_ui(viewer, pane, cell)

    def __call__(self, term: nu.Nu) -> nu.Nu:
        """The term, every bare ui chain landing under the cell."""
        return nu.shape.reroot(term, self._under, rooted=rooted)


# --- Arms ----------------------------------------------------------------------


class _Made(nu.Shape):
    """What a create from the browser made, handed back by its add or install."""

    id = nu.ObjectRef.slot()
    name = nu.ObjectRef.slot()


class Arms:
    """Arm factory for one feed: its label, and the tab's toast ref its event arms report to.

    Args:
        label: What its failures print under.
        toasts: The tab's :class:`~nuspace.web.ui.toaster.ToastRef`. Not given for a feed with no events.
    """

    __slots__ = ("label", "toasts")

    def __init__(self, label: str, toasts: Ref | Unset = UNSET) -> None:
        self.label = label
        self.toasts = toasts

    def report(self, what: str, error: nu.Nu) -> nu.Nu:
        """Say ``error`` went wrong in ``what``, one line on this process's stdout."""
        return report(f"web {self.label}", what, error)

    def guard(self, term: nu.Nu, what: str) -> nu.Nu:
        """Run ``term``, and survive it raising: report and end it. For one step inside an arm, a ship."""
        return isolated(term, f"web {self.label}", what)

    def kept(self, term: nu.Nu, what: str) -> nu.Nu:
        """Run ``term``, an arm, again whenever it raises, after a backoff, each failure reported.

        A tab's arm is never lost to one failed watch: a level feed run again
        ships what is true now.
        """
        return kept(term, f"web {self.label}", what)

    def toasted(self, term: nu.Nu, what: str) -> nu.Nu:
        """Run ``term``; on a raise, report it and toast its type and message on the tab.

        The one base path every user-initiated interaction fails through.
        """

        def caught(error: nu.Nu) -> nu.Nu:
            said = self.report(what, error)
            if self.toasts is UNSET:
                return said
            return said >> toast(self.toasts, ErrorType(error), ErrorMessage(error))

        return nu.TryCatch(term, catch=caught)

    def event(self, name: str, change: nu.Nu, body: Callable[[nu.Nu], nu.Nu]) -> nu.Nu:
        """One browser subscription, every event, each one toasted when it fails.

        The inner guard keeps the arm alive across a failed event and tells
        the tab; the outer runs a failed subscription again rather than
        raise and take the tab's other arms with it.

        Args:
            name: What failures say.
            change: The subscription, built fresh per arm.
            body: Builds what runs per event from the event's ref.
        """
        return self.kept(nu.ReactEvery(change, lambda ev: self.toasted(body(ev), name)), name)

    def created(
        self,
        sid: nu.StrArg,
        token: nu.StrArg,
        make: Callable[[nu.Ref, nu.Ref], nu.Nu],
        then: Callable[[nu.Str], nu.Nu] | Unset = UNSET,
    ) -> nu.Nu:
        """A create the browser sent with ``token``: ``make(id_into, name_into)``, then the tab told.

        The browser never mints ids. ``make`` is the add or the install, its
        refs in memory; ``then(id)`` runs next (eg the layout with the new
        cell in place). What it made is kept on the tab,
        ``Conn.connections[sid].created[token]``, and written to the toast
        ref as ``{op: "created", token, id, name}``, which the browser's
        create hook reads to focus, navigate or open it.
        """
        from ..ops import created  # ops reads this module

        id, name = nu.Str(_Made.id), nu.Str(_Made.name)
        steps = make(_Made.id, _Made.name)
        if then is not UNSET:
            steps = steps >> then(id)
        steps = steps >> nustd.kv.atomic(created(sid, token, id, name))
        if self.toasts is not UNSET:
            steps = steps >> write(self.toasts, "created", token=token, id=id, name=name)
        return nu.let(_Made, steps, id="", name="")

    def plane_event(self, name: str, change: nu.Nu, op: Callable[[nu.Str, nu.Nu], nu.Nu]) -> nu.Nu:
        """:meth:`event` for an op on a plane: ``op(plane_id, event)``. No ``plane_id`` raises."""
        return self.event(name, change, lambda ev: op(field_str(ev, "plane_id"), ev))

    def state(self, name: str, change: nu.Nu, ship: nu.Nu) -> nu.Nu:
        """A level watch, guarded: ship after subscribing and on every change.

        ``ship`` reads the store as it is now. A feed redraws a display, so a
        missed notification leaves it stale until the next change, which is
        fine: no re-checks.
        """
        return self.kept(nu.Reconcile(change, self.guard(ship, name)), name)

    def states(self, name: str, changes: Sequence[nu.Nu], ship: nu.Nu) -> nu.Nu:
        """:meth:`state` over several subscriptions: ship on a change of any of them.

        Args:
            name: What failures say.
            changes: Subscriptions, each built fresh, heard as one.
            ship: Reads the store and writes the browser.
        """
        return self.kept(nu.Reconcile(nu.OnAny(*changes), self.guard(ship, name)), name)

    def distinct(
        self,
        name: str,
        changes: Sequence[nu.Nu],
        read: Callable[[nu.ObjectRef], nu.Nu],
        send: Callable[[nu.Object], nu.Nu],
    ) -> nu.Nu:
        """:meth:`states` that ships only what differs from what it shipped last.

        For a display whose watches cannot name its rows (which planes sit
        above a pane, which planes a desk links), so they hear writes
        elsewhere: a wake costs the read, never a write to the browser.

        Args:
            name: What failures say.
            changes: Subscriptions, each built fresh, heard as one.
            read: Sets the value into the ref it is given, bracketed by the caller.
            send: Writes the value to the browser.
        """

        def keep(last: nu.ObjectRef) -> nu.Nu:
            def ship(held: nu.ObjectRef) -> nu.Nu:
                now = nu.Object(held)
                fresh = nu.IfDo(now != nu.Object(last), send(now) >> last.set(now))
                return read(held) >> fresh

            return self.states(name, changes, nu.let(ship, held=None))

        return nu.let(keep, last=None)


# --- Reading one event's fields ---------------------------------------------
#
# Strict on purpose: a field the browser left out, or sent as the wrong
# type, raises, and the event's guard toasts it. A malformed event never runs
# an op on a guess.


def field_str(row: nu.Nu, field: str) -> nu.Str:
    """One string field off an event. Absent or not a string raises ``ValueError``."""
    return nu.Str(EventField(row, field, "str"))


def field_ids(row: nu.Nu, field: str) -> nu.List:
    """One list of ids off an event. Absent or not a list of strings raises ``ValueError``."""
    return nu.List(EventField(row, field, "ids"))


def field_dicts(row: nu.Nu, field: str) -> nu.List:
    """One list of dicts off an event. Absent or not a list of dicts raises ``ValueError``."""
    return nu.List(EventField(row, field, "dicts"))


def field_dict(row: nu.Nu, field: str) -> nu.Dict:
    """One dict field off an event. Absent or not a dict raises ``ValueError``."""
    return nu.Dict(EventField(row, field, "dict"))


def placed(row: nu.Nu, op: Callable[..., nu.Nu]) -> nu.Nu:
    """``op`` with the event's placement: ``before=`` or ``after=`` an id, or neither for the end.

    ``op(before=id)``, ``op(after=id)`` or ``op()`` builds the op. The event names one of
    ``before`` and ``after``, or neither; a given one must be a string, and
    both raise ``ValueError``.
    """
    before = nu.Str(EventField(row, "before", "anchor"))
    after = nu.Str(EventField(row, "after", "anchor"))
    both = (before != "").and_(after != "")
    return nu.IfDo(
        both,
        nu.Raise("malformed event: give before or after, not both", exc_cls=ValueError),
        nu.IfDo(
            before != "",
            op(before=before),
            nu.IfDo(after != "", op(after=after), op()),
        ),
    )
