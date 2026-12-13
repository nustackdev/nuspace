"""What the drivers are built out of: the arm factory, and the strict readers an arm reads a browser event with.

**A failed interaction toasts.** Every browser event runs under one guard
(:meth:`Arms.event`): a raise is reported on stdout and shown on the tab as
a toast with the error's type and message, and the arm keeps listening.
A malformed event raises like any other failure: the field readers here
are strict.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv
from nu.lang import UNSET, Unset
from nuspace.utils.policies import isolated, kept, report

from ..ops import created
from ..refs._base import toast, write
from ._fields import ErrorMessage, ErrorType, EventField


if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from nustd.ui.core import Ref


__all__ = [
    "Arms",
    "field_dict",
    "field_dicts",
    "field_ids",
    "field_opt",
    "field_str",
    "placed",
]


class _Made(nu.Shape):
    """What a create from the browser made, handed back by its add or install."""

    id = nu.ObjectRef.slot()
    name = nu.ObjectRef.slot()


class Arms:
    """Arm factory for one feed: its label, and the tab's toast ref its event arms report to.

    Args:
        label: What its failures print under.
        toasts: The tab's :class:`~nuspace.web.refs.toast.ToastRef`. Not given for a feed with no events.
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
        above a slot, which planes a desk links), so they hear writes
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


def field_opt(row: nu.Nu, field: str) -> nu.Str:
    """One optional string field off an event, ``""`` when absent. Not a string raises ``ValueError``."""
    return nu.Str(EventField(row, field, "anchor"))


def field_ids(row: nu.Nu, field: str) -> nu.List:
    """One list of ids off an event. Absent or not a list of strings raises ``ValueError``."""
    return nu.List(EventField(row, field, "ids"))


def field_dicts(row: nu.Nu, field: str) -> nu.List:
    """One list of dicts off an event. Absent or not a list of dicts raises ``ValueError``."""
    return nu.List(EventField(row, field, "dicts"))


def field_dict(row: nu.Nu, field: str) -> nu.Dict:
    """One dict field off an event. Absent or not a dict raises ``ValueError``."""
    return nu.Dict(EventField(row, field, "dict"))


def placed(row: nu.Nu, op: Callable[..., nu.Nu], *, end: nu.Nu | Unset = UNSET) -> nu.Nu:
    """``op`` with the event's placement: ``before=`` or ``after=`` an id, or neither for the end.

    ``op(before=id)``, ``op(after=id)`` or ``op()`` builds the op. The event names one of
    ``before`` and ``after``, or neither; a given one must be a string, and
    both raise ``ValueError``. ``end`` runs instead of ``op()`` when neither
    is given (a create, already at the end, moves nothing).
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
            nu.IfDo(after != "", op(after=after), op() if end is UNSET else end),
        ),
    )
