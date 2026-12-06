"""Placing an id in an ordered list: before an anchor, after one, or at the end.

The one spelling of "placement is ``before=`` / ``after=`` an id, neither
means the end" that ops share. Generic: it works on any ``OrderedDictRef``,
of bool (membership, the default) or of values. The checks that make an anchor valid (it is there, it is a
sibling) are the caller's, made before this runs.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nu.lang import UNSET, Unset


if TYPE_CHECKING:
    import nu
    import nustd.kv


__all__ = ["anchor_of", "place"]


def anchor_of(before: nu.StrArg | Unset, after: nu.StrArg | Unset) -> nu.StrArg | Unset:
    """The anchor named, ``before`` or ``after``, UNSET for the end.

    Raises:
        TypeError: Both are given. Checked at build: a placement names one side.
    """
    if before is not UNSET and after is not UNSET:
        msg = "placement takes before= or after=, not both"
        raise TypeError(msg)
    return before if before is not UNSET else after


def place(
    listed: nustd.kv.OrderedDictRef,
    id: nu.StrArg,
    *,
    before: nu.StrArg | Unset = UNSET,
    after: nu.StrArg | Unset = UNSET,
    value: object = True,
) -> nu.Nu:
    """Put ``id`` into ``listed`` before or after an anchor, or at the end. One view call.

    ``value`` is what ``id`` holds, ``True`` for a membership list. ``id``
    must not be listed yet: to move one, take it out first. No bracket.

    Raises:
        TypeError: Both ``before`` and ``after`` are given, at build.
    """
    anchor_of(before, after)
    if before is not UNSET:
        return listed.insert_before(before, id, value)
    if after is not UNSET:
        return listed.insert_after(after, id, value)
    return listed.set_item(id, value)
