"""The items of a desk: their shape, and the rules they keep to.

Each has an id of its own, by which the desk keeps it, and is one of the two:

- ``{"kind": "cell", "original": <link>, "recent"?: <link>}``: a Cell alone.
- ``{"kind": "strip", "columns": [{"width"?: <px>, "panes": [<pane>, ...]}, ...]}``:
  columns side by side, the panes of each on top of each other. A pane is
  ``{"share": <number>, "original": <link>, "recent"?: <link>}``. ``share`` is
  the part of the height it takes, and those of a column add up to 1.

A link is ``{"cell": <id>, "params": {<name>: <text>}}``. ``original`` is what was
put there, and ``recent`` what a link in it led to since, which is what shows.
A strip has two panes or more, and shows a Cell once.

All here is pure. Whether a Cell is in the space is not looked at.
"""

from __future__ import annotations

from collections.abc import Mapping

import nu


__all__ = ["CellsOf", "Entries", "Items", "cells_of", "entries", "items", "problem"]


CELL, STRIP = "cell", "strip"

#: How far the shares of a column may be off 1, as a browser adds them up in floats.
_SLACK = 1e-3


def _has(held: object, *keys: str, maybe: str = "") -> bool:
    return isinstance(held, Mapping) and set(held) - {maybe} == set(keys)


def _is_id(held: object) -> bool:
    return isinstance(held, str) and held != ""


def _is_number(held: object) -> bool:
    return isinstance(held, (int, float)) and not isinstance(held, bool)


def _is_link(held: object) -> bool:
    if not (_has(held, "cell", "params") and _is_id(held["cell"])):
        return False
    params = held["params"]
    return isinstance(params, Mapping) and all(
        isinstance(one, str) for pair in params.items() for one in pair
    )


def _has_links(held: Mapping) -> bool:
    return _is_link(held["original"]) and ("recent" not in held or _is_link(held["recent"]))


def _is_pane(held: object) -> bool:
    if not _has(held, "share", "original", maybe="recent"):
        return False
    share = held["share"]
    return _is_number(share) and 0 < share <= 1 and _has_links(held)


def _is_column(held: object) -> bool:
    if not _has(held, "panes", maybe="width"):
        return False
    panes, width = held["panes"], held.get("width", 1)
    if not (_is_number(width) and 0 < width < float("inf")):
        return False
    if not (isinstance(panes, list) and panes and all(map(_is_pane, panes))):
        return False
    return abs(sum(pane["share"] for pane in panes) - 1) <= _SLACK


def _panes(item: Mapping) -> list[Mapping]:
    """All in it that has links: itself, or its panes."""
    if item["kind"] == CELL:
        return [item]
    return [pane for column in item["columns"] for pane in column["panes"]]


def _is_item(held: object) -> bool:
    if _has(held, "kind", "original", maybe="recent"):
        return held["kind"] == CELL and _has_links(held)
    if not (_has(held, "kind", "columns") and held["kind"] == STRIP):
        return False
    columns = held["columns"]
    if not (isinstance(columns, list) and all(map(_is_column, columns))):
        return False
    shown = [pane.get("recent", pane["original"])["cell"] for pane in _panes(held)]
    return len(shown) == len(set(shown)) > 1


def problem(held: object) -> str:
    """Why these are no items by their id, ``""`` when they are."""
    if not isinstance(held, Mapping):
        return f"items are by their id, not {held!r}"
    wrong = (f"this is no item: {id!r}: {one!r}" for id, one in held.items() if not _is_item(one))
    return next(wrong, "") if all(map(_is_id, held)) else "an item has no id"


def entries(held: object) -> dict[str, dict]:
    """``held`` from a browser, once they are looked at: items by their id, or a list of them with their ``id``.

    Raises:
        ValueError: They are no items.
    """
    if isinstance(held, list) and all(isinstance(one, Mapping) for one in held):
        held = {one.get("id"): {k: v for k, v in one.items() if k != "id"} for one in held}
    if wrong := problem(held):
        raise ValueError(wrong)
    return held


def items(held: Mapping[str, dict] | None) -> list[dict]:
    """What a desk keeps as a list, each with its ``id``. What is no item is left out."""
    return [{"id": id, **item} for id, item in (held or {}).items() if _is_item(item)]


def cells_of(desks: Mapping[str, Mapping] | None) -> list[str]:
    """All Cells that a link on one of ``desks`` leads to, each once."""
    links = (
        pane[link]["cell"]
        for desk in (desks or {}).values()
        for item in (desk.get("entries") or {}).values()
        if _is_item(item)
        for pane in _panes(item)
        for link in ("original", "recent")
        if link in pane
    )
    return list(dict.fromkeys(links))


CellsOf = nu.host(cells_of, name="CellsOf")
Entries = nu.host(entries, name="Entries")
Items = nu.host(items, name="Items")
