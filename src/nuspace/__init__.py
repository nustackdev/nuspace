"""nuspace: a space that runs nu programs as planes and cells.

The top level holds the everyday names only:

- the roots: :class:`Space` (what the space is) and :class:`State` (what
  programs keep); the record shapes are under :mod:`nuspace.shapes`.
- the core op modules: ``nuspace.plane``, ``.cell``, ``.run``,
  ``.execs``. Write the module in front,
  ``nuspace.plane.add(...)``. They are attributes, not submodules:
  ``import nuspace.plane`` does not work.
- places: ``nuspace.at`` (``at(path)`` gives a :class:`Cell`, whose
  ``.state(Shape)`` and ``.entity(Kind)`` reach its data), and the two
  addressing values, :class:`Cell` (the handle for any node) and
  :class:`CellPath` (path arithmetic).
- blobs: ``nuspace.Blobs`` (the space's blob store) and ``nuspace.blobs``
  (where the web device serves it: ``nuspace.blobs.url(id)``).
- brackets: ``nuspace.atomic``, ``nuspace.bracketed``.
- composition, what a plane's prog is written with: ``nuspace.cell_body``,
  ``nuspace.load``, ``nuspace.supervise``, ``nuspace.until_no_live_runs``.
- ``nuspace.specs`` (PlaneSpec, CellSpec, the registry) and
  ``nuspace.errors`` (what an op raises).

``nuspace.kernel``, ``nuspace.system.*``, ``nuspace.web``,
``nuspace.space`` and ``nuspace.utils`` stay namespaced.

Workers import this package: nothing here may pull in a server.
"""

from nuspace import errors, specs
from nuspace.ops import cell, execs, plane, run
from nuspace.ops.brackets import atomic, bracketed
from nuspace.kernel.body import cell_body, load
from nuspace.kernel.compose import supervise, until_no_live_runs
from nuspace.places import Cell, CellPath, at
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
    "cell_body",
    "errors",
    "execs",
    "load",
    "plane",
    "run",
    "specs",
    "supervise",
    "until_no_live_runs",
]
