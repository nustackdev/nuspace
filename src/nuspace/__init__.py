"""nuspace: a space that runs nu programs as planes and cells.

The top level holds the everyday names only:

- the roots: :class:`Space` (what the space is) and :class:`State` (what
  programs keep); the record shapes are under :mod:`nuspace.shapes`.
- the core op modules: ``nuspace.plane``, ``.cell``, ``.run``,
  ``.execs``. Write the module in front,
  ``nuspace.plane.add(...)``. They are attributes, not submodules:
  ``import nuspace.plane`` does not work.
- cells: :class:`Cell` (a cell by path, resolved when it runs: its
  ``.state(Shape)`` and ``.collection(Kind)`` reach its data) and
  :class:`Here` (where a body runs: ``Cell.from_entry(Here.cell)`` is its cell).
- blobs: ``nuspace.Blobs`` (the space's blob store) and ``nuspace.blobs``
  (where the web device serves it: ``nuspace.blobs.url(id)``).
- text search: ``nuspace.IndexedStrRef`` (a str slot a cell's writes keep
  searchable), ``nuspace.Search`` (the space's text index) and
  ``nuspace.search`` (``found``, a checked page of hits; ``where``, what a
  hit is of).
- brackets: ``nuspace.atomic``, ``nuspace.bracketed``.
- the kernel contract a plane's prog builds on: ``nuspace.cell_body``
  (binds ``Here``, writes the run's or exec's end) and ``nuspace.load``
  (a node's prog, its selectors applied, its marked strings indexed). How a plane runs its children is
  nuverse's (its core progs).
- Entities: :class:`Entity`, the base of a kind; the rest of the Entity
  package (protocols, ``collection``, ``search``) is ``nuspace.entity``.
- ``nuspace.specs`` (PlaneSpec, CellSpec, EntitySpec, the registry) and
  ``nuspace.errors`` (what an op raises).

``nuspace.kernel`` (``nuspace.kernel.init.*`` too), ``nuspace.web``,
``nuspace.space`` and ``nuspace.utils`` stay namespaced.

Workers import this package: nothing here may pull in a server.
"""

from nuspace import errors, search, specs
from nuspace.cell import Cell
from nuspace.entity import Entity
from nuspace.kernel.body import cell_body, load
from nuspace.kernel.here import Here
from nuspace.ops import cell, execs, plane, run
from nuspace.ops.brackets import atomic, bracketed
from nuspace.shapes import Blobs, IndexedStrRef, Search, Space, State, blobs


__all__ = [
    "Blobs",
    "Cell",
    "Entity",
    "Here",
    "IndexedStrRef",
    "Search",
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
    "search",
    "specs",
]
