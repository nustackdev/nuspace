"""nuspace: a space that runs nu programs as planes and cells.

The top level holds the everyday names only:

- the roots: :class:`Space` (what the space is) and :class:`State` (what
  programs keep); the record shapes are under :mod:`nuspace.shapes`.
- the core op modules: ``nuspace.plane``, ``.cell``, ``.plane_run``,
  ``.cell_run``, ``.worker``, ``.state``. Write the module in front,
  ``nuspace.plane.add(...)``. They are attributes, not submodules:
  ``import nuspace.plane`` does not work. ``nuspace.state`` (the ops) and
  ``nuspace.State`` (the root) differ by case only, as python modules and
  classes do.
- places: ``nuspace.at`` (``at(path)`` gives a :class:`Cell`), ``nuspace.here``,
  and the two addressing values, :class:`Cell` (the handle for any node) and
  :class:`CellPath` (path arithmetic).
- blobs: ``nuspace.Blobs`` (the space's blob store) and ``nuspace.blobs``
  (where the web device serves it: ``nuspace.blobs.url(id)``).
- brackets: ``nuspace.atomic``, ``nuspace.bracketed``.
- ``nuspace.specs`` (PlaneSpec, CellSpec, the registry) and
  ``nuspace.errors`` (what an op raises).

``nuspace.kernel``, ``nuspace.system.*``, ``nuspace.web``,
``nuspace.space`` and ``nuspace.utils`` stay namespaced.

Workers import this package: nothing here may pull in a server.
"""

from nuspace import errors, specs
from nuspace.ops import cell, cell_run, plane, plane_run, state, worker
from nuspace.ops.brackets import atomic, bracketed
from nuspace.places import Cell, CellPath, at, here
from nuspace.shapes import Blobs, Space, State, blobs


__all__ = [
    "Blobs",
    "Cell",
    "CellPath",
    "Space",
    "State",
    "at",
    "atomic",
    "blobs",
    "bracketed",
    "cell",
    "cell_run",
    "errors",
    "here",
    "plane",
    "plane_run",
    "specs",
    "state",
    "worker",
]
