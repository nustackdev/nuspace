"""The rows of a Page, from top to bottom: their shape, and the rules they keep to.

Each is one of the two:

- ``{"kind": "block", "block": <id>}``: a Block alone.
- ``{"kind": "strip", "columns": [{"blocks": [<id>, ...], "share": <number>}, ...]}``:
  columns side by side, the Blocks of each on top of each other. ``share`` is
  the part of the width it takes, and those of a strip add up to 1.

They are read in that order, a strip column by column. A row or a column has no
id: the Blocks in it say which it is.

All here is pure, and returns new rows. Each is there twice: as a function, and as a term with a big
first letter, ``Shown(rows, blocks)`` for ``shown``.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING

import nu


if TYPE_CHECKING:
    from collections.abc import Iterable


__all__ = [
    "Held",
    "Named",
    "Placed",
    "Problem",
    "Reflowed",
    "Shown",
    "Without",
    "held",
    "named",
    "placed",
    "problem",
    "reflowed",
    "reordered",
    "shown",
    "without",
]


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


def held(rows: Iterable[object]) -> list[str]:
    """The Blocks that ``rows`` name, as they are read, each once."""
    return list(dict.fromkeys(id for row in rows if _is_row(row) for id in _ids(row)))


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
    rows: Iterable[object],
    blocks: Iterable[str],
    new: Iterable[str] = (),
    at: Mapping[str, object] | None = None,
) -> list[dict]:
    """``rows`` with ``blocks`` and then ``new`` in them, those where ``at`` says. What is gone keeps its place.

    ``at`` is one of:

    - ``{"after": <id>}``: below that Block. When it has a row to itself, or is the last on the
      Page, they get rows of their own, and else they go into its column.
    - ``{"before": <id>}``: in rows of their own above the row it is in.
    - ``{"rows": [...]}``: all rows, with the new ones in them. Raises as :func:`reordered`.
    - ``{}``: last. So it is also when the Block is nowhere.
    """
    rows, blocks, new, at = list(rows), list(blocks), list(new), at or {}
    if "rows" in at:
        return reordered(at["rows"], [*blocks, *new])
    # One that is there already leaves its place.
    whole = shown(rows, [id for id in [*held(rows), *blocks] if id not in new])
    after, beside = at.get("after"), at.get("after") or at.get("before")
    nr = next((nr for nr, row in enumerate(whole) if beside in _ids(row)), None)
    if nr is None:
        return [*whole, *_alone(new)]
    if not after:
        return [*whole[:nr], *_alone(new), *whole[nr:]]
    # As they are on the screen, where one whose neighbours are gone is alone.
    seen = shown(whole, blocks)
    alone = {"kind": BLOCK, "block": after} in seen
    last = bool(seen) and _ids(seen[-1])[-1] == after
    if whole[nr]["kind"] == BLOCK or alone or last:
        return [*whole[: nr + 1], *_alone(new), *whole[nr + 1 :]]

    def below(ids: list[str]) -> list[str]:
        at = ids.index(after) + 1 if after in ids else len(ids)
        return [*ids[:at], *(new if after in ids else ()), *ids[at:]]

    columns = [{**column, "blocks": below(column["blocks"])} for column in whole[nr]["columns"]]
    return [*whole[:nr], {"kind": STRIP, "columns": columns}, *whole[nr + 1 :]]


def without(rows: Iterable[object], ids: Iterable[str]) -> list[dict]:
    """``rows`` with no place for ``ids``."""
    rows, out = list(rows), set(ids)
    return shown(rows, [id for id in held(rows) if id not in out])


def named(rows: object, ids: Mapping[str, str]) -> object:
    """``rows`` that call Blocks by other names, with the ids these stand for. One that ``ids`` lacks stays.

    For a Recipe that makes a Page with its first Blocks, and says how they sit::

        import nustd.kv as kv
        from nucell_std.state import state
        from nuspace.page.arrangement import LayoutState, Named

        rows = [{"kind": "strip", "columns": [
            {"blocks": ["chart"], "share": 0.7}, {"blocks": ["notes"], "share": 0.3},
        ]}]

        def sit(page, chart, notes):
            named = Named(rows, {"chart": chart, "notes": notes})
            return kv.atomic(state(LayoutState, page).rows.set(named))
    """
    if problem(rows):
        return rows

    def read(row: Mapping) -> dict:
        if row["kind"] == BLOCK:
            return {**row, "block": ids.get(row["block"], row["block"])}
        columns = [
            {**column, "blocks": [ids.get(id, id) for id in column["blocks"]]}
            for column in row["columns"]
        ]
        return {**row, "columns": columns}

    return [read(row) for row in rows]


def reflowed(
    rows: Iterable[object], width: float, columns: Iterable[tuple[int, int]]
) -> list[dict]:
    """The Blocks of ``rows`` in the order they are read, as many side by side as ``width`` has room for.

    ``columns`` are ``(width, count)``: the widest that ``width`` reaches says how many, and one
    when it reaches none. They are evenly wide.
    """
    ids = held(rows)
    count = max([1, *(count for _, count in sorted(c for c in columns if c[0] <= width)[-1:])])
    out: list[dict] = []
    for at in range(0, len(ids), count):
        side = ids[at : at + count]
        even = [{"blocks": [id], "share": 1 / len(side)} for id in side]
        out += _alone(side) if len(side) == 1 else [{"kind": STRIP, "columns": even}]
    return out


Held = nu.host(held, name="Held")
Problem = nu.host(problem, name="Problem")
Shown = nu.host(shown, name="Shown")
Placed = nu.host(placed, name="Placed")
Without = nu.host(without, name="Without")
Named = nu.host(named, name="Named")
Reflowed = nu.host(reflowed, name="Reflowed")
