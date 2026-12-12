"""The plane layout in plain python: the areas' shape check and the reconcile, and the hosts running them.

- :func:`layout_problem` (:data:`LayoutProblem`): why a value is not a
  layout, ``""`` when it is. What :func:`~.ops.set` checks before it writes.
- :func:`reconcile` (:data:`LayoutReconcile`): a layout kept to the plane's
  cells, every area there. It only reconciles: no op logic lives here.
- :func:`swapped` (:data:`LayoutSwapped`): a layout with one cell id
  swapped for another in every area, eg a create's token for the id it made.

The browser's ``coerceLayout`` (``plane/types.ts``) mirrors the shape check
and the reconcile step for step; one table of cases, run by both sides'
tests (``pkgs/ts/nuspace-ui/src/plane/layout/cases.json``), holds them to
the same answers.

Both pure: new values only, their inputs untouched, no randomness, the same
input the same output.

Safe for a worker to import: nothing here pulls in a server.
"""

from __future__ import annotations

from collections.abc import Mapping

import nu
from nuspace.web.utils.strips import fraction, ids, keys_problem, listed, rescaled, shares_problem


__all__ = [
    "AREAS",
    "BODY",
    "KIND_CELL",
    "KIND_STRIP",
    "RAILS",
    "LayoutProblem",
    "LayoutReconcile",
    "LayoutSwapped",
    "RowsProblem",
    "areas_of",
    "layout_problem",
    "reconcile",
    "row_cells",
    "rows_problem",
    "swapped",
]


#: The two kinds of row.
KIND_CELL = "cell"
KIND_STRIP = "strip"

#: A pane's five areas, in reading order: what the reconcile reads first keeps a cell.
AREAS = ("top", "left", "body", "right", "bottom")

#: The scrolling middle: an old list layout, and every cell no area holds.
BODY = "body"

#: The rails beside body: cell rows only.
RAILS = frozenset({"left", "right"})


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
    places, a strip left with one cell, are the reconcile's.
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


def areas_of(layout: object) -> Mapping:
    """``layout`` as areas: a plain list of rows (an older value) is body, a dict is itself, else none."""
    if isinstance(layout, list):
        return {BODY: layout}
    return layout if isinstance(layout, Mapping) else {}


def layout_problem(layout: object) -> str:
    """Why ``layout`` is not a layout, ``""`` when it is. Plain python, what :data:`LayoutProblem` runs.

    Either a plain list of rows (:func:`rows_problem`, read as body), or a
    dict of areas: keys among :data:`AREAS`, each optional, each a list of
    rows on the shape; ``left`` and ``right`` hold cell rows only.
    """
    if isinstance(layout, list):
        return rows_problem(layout)
    if not isinstance(layout, Mapping):
        return "layout is not a dict of areas or a list of rows"
    stray = sorted(str(k) for k in layout if k not in AREAS)
    if stray:
        return f"layout has areas {stray}, wants some of {list(AREAS)}"
    for area in AREAS:
        if area not in layout:
            continue
        rows = layout[area]
        if not isinstance(rows, list):
            return f"{area} is not a list of rows"
        for r, row in enumerate(rows):
            at = f"{area} row {r}"
            said = _row_problem(row, at)
            if said:
                return said
            if area in RAILS and row["kind"] != KIND_CELL:
                return f"{at} is a strip: a rail holds cell rows only"
    return ""


#: ``LayoutProblem(layout)``: :func:`layout_problem`.
LayoutProblem = nu.host(layout_problem, name="LayoutProblem")


def row_cells(row: Mapping) -> list[str]:
    """The cells a row on the shape holds, in reading order: a strip's column by column."""
    if row["kind"] == KIND_CELL:
        return [row["cell"]]
    return [cell for column in row["columns"] for cell in column["cells"]]


# --- The reconcile -----------------------------------------------------------------------


def _kept(row: Mapping, on_plane: set[str], seen: set[str]) -> dict | None:
    """A new ``row`` holding only its cells on the plane and not ``seen``, ``seen`` taking them. None for none.

    Then the strip rules: an empty column goes, the shares left rescale to
    sum 1, a strip left with one cell becomes a cell row, an empty one goes.
    """
    if row["kind"] == KIND_CELL:
        cell = row["cell"]
        if cell not in on_plane or cell in seen:
            return None
        seen.add(cell)
        return {"kind": KIND_CELL, "cell": cell}
    columns = []
    for column in row["columns"]:
        kept = []
        for cell in column["cells"]:
            if cell in on_plane and cell not in seen:
                seen.add(cell)
                kept.append(cell)
        if kept:
            columns.append({"cells": kept, "share": column["share"]})
    columns = rescaled(columns, len(row["columns"]))
    left = [cell for column in columns for cell in column["cells"]]
    if not left:
        return None
    if len(left) == 1:
        return {"kind": KIND_CELL, "cell": left[0]}
    return {"kind": KIND_STRIP, "columns": columns}


def reconcile(layout: object, cells: object) -> dict[str, list[dict]]:
    """``layout`` kept to ``cells``, the plane's cell ids. Plain python, what :data:`LayoutReconcile` runs.

    One pass over the areas in reading order (:data:`AREAS`), one ``seen``
    set across them:

    - a plain list of rows (an older value) reads as body;
    - a cell not in ``cells`` (removed, transferred out) is dropped, then the
      strip rules (:func:`_kept`);
    - a cell in two places: the first in reading order keeps it;
    - an area that is not a list is dropped whole, a row off the shape is
      dropped, a strip in a rail is dropped: their cells then go last;
    - a cell in ``cells`` no area holds goes last in body, as its own cell
      row, in ``cells`` order. An empty layout is every cell its own row.

    Every area is there in what comes back, ``[]`` for an empty one.
    Pure: new rows, ``layout`` and ``cells`` left as they were. Cost:
    O(rows + cells).
    """
    on_plane = [c for c in dict.fromkeys(listed(cells)) if isinstance(c, str)]
    on_set = set(on_plane)
    seen: set[str] = set()
    areas = areas_of(layout)
    out: dict[str, list[dict]] = {area: [] for area in AREAS}
    for area in AREAS:
        rows = areas.get(area)
        if not isinstance(rows, list):
            continue
        for r, row in enumerate(rows):
            if _row_problem(row, f"row {r}"):
                continue
            if area in RAILS and row["kind"] != KIND_CELL:
                continue
            kept = _kept(row, on_set, seen)
            if kept is not None:
                out[area].append(kept)
    out[BODY].extend({"kind": KIND_CELL, "cell": c} for c in on_plane if c not in seen)
    return out


#: ``LayoutReconcile(layout, cells)``: :func:`reconcile`, what :func:`~.ops.get` and :func:`~.ops.set` run.
LayoutReconcile = nu.host(reconcile, name="LayoutReconcile")


def _swapped_rows(rows: object, old: object, new: object) -> object:
    if not isinstance(rows, list):
        return rows

    def cell(c: object) -> object:
        return new if c == old else c

    out: list[object] = []
    for row in rows:
        if isinstance(row, Mapping) and row.get("kind") == KIND_CELL:
            out.append({**row, "cell": cell(row.get("cell"))})
        elif isinstance(row, Mapping) and isinstance(row.get("columns"), list):
            columns = [
                {**c, "cells": [cell(x) for x in c["cells"]]}
                if isinstance(c, Mapping) and isinstance(c.get("cells"), list)
                else c
                for c in row["columns"]
            ]
            out.append({**row, "columns": columns})
        else:
            out.append(row)
    return out


def swapped(layout: object, old: object, new: object) -> object:
    """``layout`` with cell ``old`` read as ``new`` wherever it sits, in every area.

    A plain list of rows stays a list; a dict of areas stays a dict, each
    area swapped. Anything off the shape is left as it is.
    """
    if isinstance(layout, Mapping):
        return {k: _swapped_rows(v, old, new) for k, v in layout.items()}
    return _swapped_rows(layout, old, new)


#: ``LayoutSwapped(layout, old, new)``: :func:`swapped`, a create's token for the id it made.
LayoutSwapped = nu.host(swapped, name="LayoutSwapped")
