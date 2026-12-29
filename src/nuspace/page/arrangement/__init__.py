"""Arrangement: where the Blocks of a Page sit. Each kind of Page has one.

- :class:`Layout` (:mod:`.layout`): rows, which the Page keeps.
- :mod:`.rows`: the shape of those rows, and their rules.
- :class:`Arrangement` (:mod:`.base`): what each of them says.
- :class:`ArrangementRef` (:mod:`.ref`): the rows as the browser gets and changes them.
"""

from .base import Arrangement
from .layout import Layout, LayoutState
from .ref import ArrangementRef


__all__ = ["Arrangement", "ArrangementRef", "Layout", "LayoutState"]
