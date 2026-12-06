"""Cells by path: :class:`Cell`, a Form over a path's segments, resolved when its exits run.

One job per module, dependencies one way, each importing only those above it:

- :mod:`.path`: segments to normalized navigation items. Pure.
- :mod:`.navigate`: items to the entry they reach, ``(container, node)``, over Space's views.
- :mod:`.interactions`: :class:`~.interactions.Resolve`, the one node that reads the store.
- :mod:`.surface`: :class:`~.surface.CellSurface`, the arithmetic and the exits.
- :mod:`.form`: :class:`Cell` and its constructors.

``nuspace.cell`` is the cell ops module; this package is ``nuspace.cell``
only to an import (``from nuspace.cell import Cell``).
"""

from .form import Cell


__all__ = ["Cell"]
