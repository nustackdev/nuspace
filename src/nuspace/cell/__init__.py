"""Cells by path: :class:`CellRef`, the parse layer and the navigate layer.

- :mod:`.path`: segments to normalized navigation items. Pure, no store.
- :mod:`.navigate`: items to the entry they reach, by reads of Space's views.
- :mod:`.ref`: :class:`CellRef`, the term holding a path, and its exits.

``nuspace.cell`` is the cell ops module; this package is ``nuspace.cell``
only to an import (``from nuspace.cell import CellRef``). Every submodule
loads here, so a later import never rebinds the name.
"""

from . import navigate, path
from .ref import CellRef


__all__ = ["CellRef", "navigate", "path"]
