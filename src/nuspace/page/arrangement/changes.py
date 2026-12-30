"""What to tell a browser that has one list, so that it has another: :func:`changes`, the fewest there are."""

from __future__ import annotations

from bisect import bisect_left
from typing import TYPE_CHECKING

import nu


if TYPE_CHECKING:
    from .ref import ArrangementRef


__all__ = ["Changes", "changes", "send"]


def _in_order(places: list[int]) -> set[int]:
    """The most of ``places`` that are in order already, by where they are in the list."""
    # For each length the run that ends lowest: its last value, and where that is.
    values: list[int] = []
    ends: list[int] = []
    before: list[int] = []
    for nr, place in enumerate(places):
        length = bisect_left(values, place)
        before.append(ends[length - 1] if length else -1)
        values[length : length + 1] = [place]
        ends[length : length + 1] = [nr]
    kept: set[int] = set()
    at = ends[-1] if ends else -1
    while at != -1:
        kept.add(at)
        at = before[at]
    return kept


def changes(there: list[str], ids: list[str]) -> list[dict]:
    """From the list ``there`` to ``ids``, one after the other. No id is twice in either.

    First ``{"remove": <ids>}`` for what goes, then ``{"insert": <ids>, "after": <id>}`` for what
    comes or moves, from the top down, with ``""`` for the start. As few as can be move.
    """
    wanted = set(ids)
    gone = [id for id in there if id not in wanted]
    place = {id: nr for nr, id in enumerate(there)}
    common = [id for id in ids if id in place]
    stays = {common[nr] for nr in _in_order([place[id] for id in common])}
    said: list[dict] = [{"remove": gone}] if gone else []
    last, fresh = "", True
    for id in ids:
        if id in stays:
            fresh = True
        elif fresh:
            said.append({"insert": [id], "after": last})
            fresh = False
        else:
            said[-1]["insert"].append(id)
        last = id
    return said


Changes = nu.host(changes, name="Changes")


def send(ref: ArrangementRef, there: nu.ListArg[str], ids: nu.ListArg[str]) -> nu.Nu:
    """Tell the browser, which has the list ``there``, to have ``ids``."""

    def one(change: nu.Ref) -> nu.Nu:
        said = nu.Dict(change)
        return nu.IfDo(
            said.contains("remove"),
            ref.remove(nu.List(said.get_item("remove", []))),
            ref.insert(nu.List(said.get_item("insert", [])), said.get_item("after", "")),
        )

    return nu.ForEachDo(Changes(there, ids), one)
