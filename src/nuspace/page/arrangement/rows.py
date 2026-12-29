"""The rows of a Page, from top to bottom: their shape, and the rules they keep to.

Each is one of the two:

- ``{"kind": "block", "block": <id>}``: a Block alone.
- ``{"kind": "strip", "columns": [{"blocks": [<id>, ...], "share": <number>}, ...]}``:
  columns side by side, the Blocks of each on top of each other. ``share`` is
  the part of the width it takes, and those of a strip add up to 1.

They are read in that order, a strip column by column. A row or a column has no
id: the Blocks in it say which it is.

All here is pure, and returns new rows.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING

import nu


if TYPE_CHECKING:
    from collections.abc import Iterable


__all__ = ["Placed", "Reordered", "Shown", "placed", "problem", "reordered", "shown"]


BLOCK, STRIP = "block", "strip"

#: How far the shares of a strip may be off 1, as a browser adds them up in floats.
_SLACK = 1e-3


def _has(held: object, *keys: str) -> bool:
    return isinstance(held, Mapping) and set(held) == set(keys)


def _is_id(held: object) -> bool:
    return isinstance(held, str) and held != ""


def _is_column(held: object) -> bool:
    if not _has(held, "blocks", "share"):
        return False
    blocks, share = held["blocks"], held["share"]
    number = isinstance(share, (int, float)) and not isinstance(share, bool)
    ids = isinstance(blocks, list) and blocks and all(map(_is_id, blocks))
    return bool(ids and number and 0 < share <= 1)


def _is_row(held: object) -> bool:
    if _has(held, "kind", "block"):
        return held["kind"] == BLOCK and _is_id(held["block"])
    if not (_has(held, "kind", "columns") and held["kind"] == STRIP):
        return False
    columns = held["columns"]
    if not (isinstance(columns, list) and columns and all(map(_is_column, columns))):
        return False
    return abs(sum(column["share"] for column in columns) - 1) <= _SLACK


def problem(rows: object) -> str:
    """Why these are no rows, ``""`` when they are. Which Blocks they name is not looked at."""
    if not isinstance(rows, list):
        return f"rows are a list, not {rows!r}"
    return next((f"this is no row: {row!r}" for row in rows if not _is_row(row)), "")


def _alone(ids: Iterable[str]) -> list[dict]:
    return [{"kind": BLOCK, "block": id} for id in ids]


def _ids(row: Mapping) -> list[str]:
    if row["kind"] == BLOCK:
        return [row["block"]]
    return [id for column in row["columns"] for id in column["blocks"]]


def _taken(row: Mapping, left: dict[str, bool]) -> list[dict]:
    """``row`` with only the Blocks in ``left``, which go from there. No row, or one."""

    def take(ids: Iterable[str]) -> list[str]:
        return [id for id in ids if left.pop(id, False)]

    if row["kind"] == BLOCK:
        return _alone(take([row["block"]]))
    columns = [{**column, "blocks": take(column["blocks"])} for column in row["columns"]]
    kept = [column for column in columns if column["blocks"]]
    ids = [id for column in kept for id in column["blocks"]]
    if len(ids) < 2:
        return _alone(ids)
    if len(kept) < len(columns):
        # What is free now goes to the others, each in proportion.
        total = sum(column["share"] for column in kept)
        kept = [{**column, "share": column["share"] / total} for column in kept]
    return [{"kind": STRIP, "columns": kept}]


def shown(rows: Iterable[object], blocks: Iterable[str]) -> list[dict]:
    """``rows`` with each of ``blocks`` once, and no other.

    One that is in two places stays in the first. One that is in none comes
    last, alone, and so do those of what is no row. A column with none left
    goes, and a strip with only one Block left is that Block alone.
    """
    left = dict.fromkeys(blocks, True)
    kept = [one for row in rows if _is_row(row) for one in _taken(row, left)]
    return kept + _alone(left)


def reordered(rows: object, blocks: Iterable[str]) -> list[dict]:
    """``rows`` from a browser, for these ``blocks``, as :func:`shown`.

    Raises:
        ValueError: They are no rows.
    """
    if wrong := problem(rows):
        raise ValueError(wrong)
    return shown(rows, blocks)


def placed(
    rows: Iterable[object], blocks: Iterable[str], new: Iterable[str] = (), after: str | None = None
) -> list[dict]:
    """``rows`` with ``blocks`` and then ``new`` in them, those below ``after``. What is gone keeps its place.

    ``after`` is ``None`` for the top. Below one that has a row to itself, or
    is the last on the Page, they get rows of their own, and else they go into
    its column. When it is nowhere they come last.
    """
    rows, blocks = list(rows), list(blocks)
    held = [id for row in rows if _is_row(row) for id in _ids(row)]
    whole = shown(rows, [*held, *blocks])
    if after is None:
        return [*_alone(new), *whole]
    at = next((nr for nr, row in enumerate(whole) if after in _ids(row)), len(whole))
    # As they are on the screen, where one whose neighbours are gone is alone.
    seen = shown(whole, blocks)
    alone = {"kind": BLOCK, "block": after} in seen
    last = bool(seen) and _ids(seen[-1])[-1] == after
    if at == len(whole) or whole[at]["kind"] == BLOCK or alone or last:
        return [*whole[: at + 1], *_alone(new), *whole[at + 1 :]]

    def below(ids: list[str]) -> list[str]:
        nr = ids.index(after) + 1 if after in ids else len(ids)
        return [*ids[:nr], *(new if after in ids else ()), *ids[nr:]]

    columns = [{**column, "blocks": below(column["blocks"])} for column in whole[at]["columns"]]
    return [*whole[:at], {"kind": STRIP, "columns": columns}, *whole[at + 1 :]]


Shown = nu.host(shown, name="Shown")
Reordered = nu.host(reordered, name="Reordered")
Placed = nu.host(placed, name="Placed")
