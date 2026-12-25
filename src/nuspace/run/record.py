"""``Run``: a term that says how to reach what is written down of one run."""

from __future__ import annotations

from operator import itemgetter
from typing import TYPE_CHECKING, Any

import nu
import nustd.kv as kv
from nu.lang import Form, Null, Surface, is_null
from nuspace.cell.cell import Cell
from nuspace.errors import Missing
from nuspace.store import Space


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nu.lang import NoneArg


__all__ = ["Run", "known", "known_or_none", "runs_of"]


@nu.host
def _LookUp(id: str | Null, runs: Mapping) -> str | Null:  # noqa: N802
    return id if is_null(id) or id in runs else Null(str(id))


def _known(run: str | Null, runs: Mapping) -> str:
    if is_null(run) or run not in runs:
        msg = f"no run {(run.hint or repr(run)) if is_null(run) else run}"
        raise Missing(msg)
    return run


_Known = nu.host(_known, name="Known")


@nu.host
def _KnownOrNone(run: str | Null | None, runs: Mapping) -> str | None:  # noqa: N802
    return None if run is None else _known(run, runs)


def known(run: nu.StrArg) -> nu.Nu:
    """The id of ``run``, for what needs one.

    Raises:
        Missing: It is NULL, a ``Run`` that leads nowhere, or an id that is no run.
    """
    return _Known(run, Space.runs)


def known_or_none(run: nu.StrArg | NoneArg) -> nu.Nu:
    """As :func:`known`, but ``None`` is no run and stays ``None``."""
    return _KnownOrNone(run, Space.runs)


def _ids(rows: nu.Ref, key: nu.StrArg) -> nu.Iterator:
    """The run ids in the row at ``key``, in order. None when there is no such row."""
    return nu.Iterator(kv.atomic(nu.Iter(nu.If(rows.contains(key), rows[key].ids.keys(), []))))


class Run(Surface, Form[str]):
    """One run, or none. Yields its id, or NULL.

    ``Run(id)`` trusts its id, :meth:`from_id` looks. As with a
    :class:`~nuspace.cell.Cell`, what it has is a property, what has to be
    looked for is a method, and all of it reads NULL or is empty when there is
    no run. Streams yield ids::

        nu.ForEachDo(Run(id).children(), lambda id: nu.print(Run(id).cell.name, Run(id).exit))

    A run that is going has no ``ended_at`` and no ``exit``. Neither has one
    whose process died.
    """

    @classmethod
    def from_id(cls, id: nu.StrArg) -> Run:
        """The run with this id. None when the space has no such run."""
        return cls(kv.atomic(_LookUp(id, Space.runs)))

    @property
    def _key(self) -> nu.Nu:
        """The id, ``""`` when there is no run. Nothing is ever stored under ``""``."""
        return nu.Fallback(self, "")

    # --- what it has ---

    def exists(self) -> nu.Bool:
        """Whether there is a run."""
        return self.is_null().not_()

    @property
    def id(self) -> nu.Str:
        """Its id."""
        return nu.Str(self)

    @property
    def cell(self) -> Cell:
        """The cell it is a run of."""
        return Cell(kv.atomic(Space.runs[self._key].cell))

    @property
    def spec(self) -> nu.Str:
        """The id of the Spec the cell held when the run began. NULL when it had no content, as the next two."""
        return nu.Str(kv.atomic(Space.runs[self._key].spec))

    @property
    def version(self) -> nu.Str:
        """The version of the Spec the cell named then."""
        return nu.Str(kv.atomic(Space.runs[self._key].version))

    @property
    def args(self) -> nu.Str:
        """The args the cell had then."""
        return nu.Str(kv.atomic(Space.runs[self._key].args))

    @property
    def started_at(self) -> nu.Float:
        """When it began, in seconds since the epoch."""
        return nu.Float(kv.atomic(Space.runs[self._key].started_at))

    @property
    def ended_at(self) -> nu.Float:
        """When it ended. NULL until then, as ``exit``."""
        return nu.Float(kv.atomic(Space.runs[self._key].ended_at))

    @property
    def exit(self) -> nu.Str:
        """How it ended: ``ok``, ``failed`` or ``cancelled``."""
        return nu.Str(kv.atomic(Space.runs[self._key].exit))

    @property
    def error(self) -> nu.Str:
        """What went wrong. NULL unless it failed."""
        return nu.Str(kv.atomic(Space.runs[self._key].error))

    # --- the runs around it ---

    def parent(self) -> Run:
        """The run whose program started it. None for a root run."""
        return Run(kv.atomic(Space.run_indexes.parents[self._key]))

    def children(self) -> nu.Iterator:
        """The ids of the runs its program started, in order."""
        return _ids(Space.run_children, self._key)

    # --- watching ---

    def on_change(self) -> nu.Nu[Any]:
        """Told when it ends. Hands on its id. For a reactive flow, as the watches of a ``Cell``.

        Raises:
            Missing: No such run, when the subscription opens.
        """
        # A stored key is ("/", "runs", id, "exit").
        return kv.atomic(Space.runs[known(self)].on_change(emit=itemgetter(2)))


def runs_of(cell: nu.StrArg) -> nu.Iterator:
    """The ids of all runs of ``cell``, in the order they began."""
    return _ids(Space.run_indexes.by_cell, nu.Fallback(cell, ""))
