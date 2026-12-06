"""nuspace: a space that runs nu programs as planes and cells.

The top level holds the everyday names only:

- the roots: :class:`Space` (what the space is) and :class:`State` (what
  programs keep); the record shapes are under :mod:`nuspace.shapes`.
- the core op modules: ``nuspace.plane``, ``.cell``, ``.run``,
  ``.execs``. Write the module in front,
  ``nuspace.plane.add(...)``. They are attributes, not submodules:
  ``import nuspace.plane`` does not work.
- cells: :class:`Cell` (a cell by path, resolved when it runs: its
  ``.state(Shape)`` and ``.entity(Kind)`` reach its data) and
  :class:`Here` (where a body runs: ``Cell.from_entry(Here.cell)`` is its cell).
- blobs: ``nuspace.Blobs`` (the space's blob store) and ``nuspace.blobs``
  (where the web device serves it: ``nuspace.blobs.url(id)``).
- brackets: ``nuspace.atomic``, ``nuspace.bracketed``.
- the kernel contract a plane's prog builds on: ``nuspace.cell_body``
  (binds ``Here``, writes the run's or exec's end) and ``nuspace.load``
  (a node's prog, its selectors applied). How a plane runs its children is
  nuverse's (its core progs).
- entities: :class:`BaseEntity` and :class:`Entity` (a Shape that is
  indexed and carries verbs, reached through ``cell.entity(Kind)``) and
  :class:`EntitySpec` (how an extension registers one).
- ``nuspace.specs`` (PlaneSpec, CellSpec, the registry) and
  ``nuspace.errors`` (what an op raises).

``nuspace.kernel`` (``nuspace.kernel.init.*`` too), ``nuspace.web``,
``nuspace.space`` and ``nuspace.utils`` stay namespaced.

Workers import this package: nothing here may pull in a server.
"""

from nuspace import errors, specs
from nuspace.cell import Cell
from nuspace.entity import BaseEntity, Entity
from nuspace.kernel.body import cell_body, load
from nuspace.kernel.here import Here
from nuspace.ops import cell, execs, plane, run
from nuspace.ops.brackets import atomic, bracketed
from nuspace.shapes import Blobs, Space, State, blobs
from nuspace.specs import EntitySpec


__all__ = [
    "BaseEntity",
    "Blobs",
    "Cell",
    "Entity",
    "EntitySpec",
    "Here",
    "Space",
    "State",
    "atomic",
    "blobs",
    "bracketed",
    "cell",
    "cell_body",
    "errors",
    "execs",
    "load",
    "plane",
    "run",
    "specs",
]
