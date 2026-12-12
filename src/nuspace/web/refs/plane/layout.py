"""The Layout mixin's rows on the wire: their shape and its check, in plain python and as a host.

A Layout plane arranges its cells in one plain value, read and written
whole: a list of rows, each

- ``{kind: "cell", cell}``: a cell alone on its row;
- ``{kind: "strip", columns: [{cells, share}]}``: columns side by side at
  their shares (summing to 1), the cells of a column stacked.

No item ids: a row or a column is addressed by the cells in it.
:func:`rows_problem` (:data:`RowsProblem`) says why a list is not a
layout, ``""`` when it is: what the browser's ``layout`` event and the
``layout`` prop must hold. Which cells the rows hold, and how they are
kept in step with the plane, is the prog's.

Safe for a worker to import: nothing here pulls in a server.
"""

from __future__ import annotations

from collections.abc import Mapping

import nu
from nuspace.utils.strips import fraction, ids, keys_problem, shares_problem


__all__ = ["KIND_CELL", "KIND_STRIP", "RowsProblem", "rows_problem"]


#: The two kinds of row.
KIND_CELL = "cell"
KIND_STRIP = "strip"


# --- The shape ---------------------------------------------------------------------------


def _column_problem(column: object, at: str) -> str:
    said = keys_problem(column, {"cells", "share"}, at)
    if said:
        return said
    cells = column["cells"]  # type: ignore[index]
    if not ids(cells) or not cells or "" in cells:
        return f"{at} cells is not a list of cell ids"
    if not fraction(column["share"]):  # type: ignore[index]
        return f"{at} share is not a number in (0, 1]"
    return ""


def _row_problem(row: object, at: str) -> str:
    if not isinstance(row, Mapping):
        return f"{at} is not a dict"
    kind = row.get("kind")
    if kind == KIND_CELL:
        said = keys_problem(row, {"kind", "cell"}, at)
        if said:
            return said
        cell = row["cell"]
        return "" if isinstance(cell, str) and cell else f"{at} cell is not a cell id"
    if kind == KIND_STRIP:
        said = keys_problem(row, {"kind", "columns"}, at)
        if said:
            return said
        columns = row["columns"]
        if not isinstance(columns, list) or not columns:
            return f"{at} has no columns"
        for c, column in enumerate(columns):
            said = _column_problem(column, f"{at} column {c}")
            if said:
                return said
        return shares_problem(columns, at)
    return f"{at} kind is not {KIND_CELL!r} or {KIND_STRIP!r}"


def rows_problem(rows: object) -> str:
    """Why ``rows`` is not a layout, ``""`` when it is. Plain python, what :data:`RowsProblem` runs.

    A list of rows, each ``{kind: "cell", cell}`` or ``{kind: "strip",
    columns}``, a column ``{cells, share}``: ``cells`` a non-empty list of
    cell ids, ``share`` a number in ``(0, 1]``, a strip's shares summing to
    1. No cell is looked up: which cells are on the plane, a cell in two
    places, a strip left with one cell, are the prog's to settle.
    """
    if not isinstance(rows, list):
        return "layout is not a list of rows"
    for r, row in enumerate(rows):
        said = _row_problem(row, f"row {r}")
        if said:
            return said
    return ""


#: ``RowsProblem(rows)``: :func:`rows_problem`.
RowsProblem = nu.host(rows_problem, name="LayoutRowsProblem")
