"""``Cell``: a cell by path, a Form over a list of segments, and its constructors.

A Cell is logical, not structural: its body is a list of path segments,
each a term or a literal. Evaluating one gives the evaluated segments,
nothing resolved; its exits (:mod:`.surface`) resolve them when they run::

    Cell.from_path("/team/notes")       absolute, or id-anchored ("@p_19a/notes")
    Cell.from_id(node)                  a node by id: the one segment "@" + node
    Cell.from_entry(plane, node)        an entry; Cell.from_entry(Here.cell) takes an entry list
    Cell(segments)                      raw: any term yielding a segment list

Imports: :mod:`.surface` only.
"""

from __future__ import annotations

import nu
from nu.lang import UNSET, Form, Unset

from .surface import CellSurface


__all__ = ["Cell"]


class Cell(CellSurface, Form[list]):
    """A cell by path: a Form over a list of segment terms, resolved by its exits when they run.

    Strict: a path that finds nothing raises :class:`~nuspace.errors.Missing`
    when an exit runs; a malformed one raises ``ValueError``.
    """

    @classmethod
    def from_path(cls, path: nu.StrArg) -> Cell:
        """The cell at ``path``: absolute (``/team/notes``) or id-anchored (``@p_19a/notes``)."""
        return cls(nu.List.of(path))

    @classmethod
    def from_id(cls, node: nu.StrArg) -> Cell:
        """The node ``node`` through its canonical parent: the one segment ``"@" + node``."""
        return cls(nu.List.of(nu.Str("@") + node))

    @classmethod
    def from_entry(cls, container: nu.StrArg | nu.ListArg, node: nu.StrArg | Unset = UNSET) -> Cell:
        """``node`` as reached through plane ``container`` (``""`` for root).

        With ``node`` unset, ``container`` is an entry list term instead
        (``Here.cell``): a list of ids, the last the node, the one before it
        the container.
        """
        if node is UNSET:
            return cls(nu.List.of(container))
        return cls(nu.List.of(nu.List.of(container, node)))
