"""``add``: write down that a run began."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv as kv
import nustd.time
from nu.lang import UNSET, Unset
from nuspace.cell.walk import known as known_cell
from nuspace.run.record import known_or_none
from nuspace.store import Space, new_run_id


if TYPE_CHECKING:
    from nu.lang import NoneArg


__all__ = ["add"]


class _Args(nu.Shape):
    """What ``add`` was given, each read once, and the new id."""

    run = nu.StrRef.slot()
    cell = nu.StrRef.slot()
    #: ``None`` for a root run.
    parent = nu.StrRef.slot()


def add(
    cell: nu.StrArg, *, parent: nu.StrArg | NoneArg = None, into: nu.Ref | Unset = UNSET
) -> nu.Nu:
    """Write down that a run of ``cell`` began. It has not ended until :func:`end` says so.

    Args:
        cell: The cell. Its content is copied, if it has any.
        parent: The run that started this one. ``None`` for a root run.
        into: A ref set to the new id.

    Raises:
        Missing: No such cell or parent.
    """
    run, parents = _Args.run, Space.run_indexes.parents
    record, held = Space.runs[run], Space.content[_Args.cell]
    content = (
        record.spec.set(held.spec) >> record.version.set(held.version) >> record.args.set(held.args)
    )
    below = Space.run_children[_Args.parent].ids.set_item(run, True)
    added = (
        record.cell.set(_Args.cell)
        >> nu.IfDo(held.spec.exists(), content)
        >> record.started_at.set(nustd.time.time())
        >> Space.run_children[run].ids.set({})
        >> Space.run_indexes.by_cell[_Args.cell].ids.set_item(run, True)
        >> nu.IfDo(_Args.parent.is_(None).not_(), below >> parents.set_item(run, _Args.parent))
    )
    if into is not UNSET:
        added = added >> into.set(run)
    values = {"run": new_run_id(), "cell": known_cell(cell), "parent": known_or_none(parent)}
    return kv.atomic(nu.let(_Args, added, **values))
