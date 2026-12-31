"""A table: rows and columns that are edited in place."""

from __future__ import annotations

import nu
import nustd.kv as kv
import nustd.ui as ui
from nucell.recipe import Recipe
from nucell.spec import Spec
from nucell_std.state import state
from nuspace.page import made
from nustd.ui.table import Row, sync


__all__ = ["TABLE", "TABLE_RECIPE", "Sheet"]


#: The columns of a new table.
COLUMNS = (
    {"key": "name", "label": "Name"},
    {"key": "notes", "label": "Notes"},
    {"key": "done", "label": "Done", "kind": "bool"},
)


class Sheet(nu.Shape):
    """What it keeps, laid out as :func:`nustd.ui.table.sync` has it."""

    #: By key. One that isn't in ``order`` shows last.
    rows = kv.DictRef.slot(Row)
    order = kv.ListRef.slot(str)
    columns = kv.ListRef.slot(object)
    sort = kv.ObjectRef.slot()


class View(nu.Shape):
    """What it draws."""

    table = ui.DataTableRef.slot(
        columns=list(COLUMNS),
        label="Table",
        selection="multi",
        editable=True,
        addable=True,
        deletable=True,
        draggable=True,
        columns_editable=True,
    )


def table() -> nu.Nu:
    """The table, equal to what is kept, both ways."""
    sheet = state(Sheet)
    synced = sync(View.table, sheet.rows, sheet.order, sheet.columns, sort=sheet.sort)
    # Its own brackets are on ``State`` alone, and ``state`` looks the Cell up in ``Store``.
    return kv.atomic_steps(synced)


def _table(
    rows: nu.ListArg[dict[str, object]] = ({}, {}, {}),
    columns: nu.ListArg[dict[str, object] | str] = COLUMNS,
) -> nu.Nu:
    """``rows`` have their values by the key of a column.

    A column is ``{"key": "done", "label": "Done", "kind": "bool"}``, or just
    its key. The kinds are ``text``, ``number``, ``bool`` and ``select``.
    """

    def keep(id: nu.Ref) -> nu.Nu:
        sheet = state(Sheet, id)

        def add(row: nu.Ref) -> nu.Nu:
            key = nu.Str("r") + nu.str(row[0])
            return sheet.rows[key].cells.set(row[1]) >> sheet.order.append(key)

        empty = sheet.order.set(nu.List.create()) >> sheet.columns.set(nu.list(columns))
        return kv.atomic(empty >> nu.ForEachDo(nu.Enumerate(rows, 1), add))

    return made("table", cls=["block"], spec="nuspace.table", version=TABLE.version, keep=keep)


TABLE = Spec("table", "0.1.0", table)

TABLE_RECIPE = Recipe(
    "table",
    "An editable data table, its rows kept in the block.",
    _table,
    {"title": "Table", "icon": "lucide:table", "group": "data", "is_block": True},
)
