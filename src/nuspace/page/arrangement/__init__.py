"""Arrangement: where the Blocks of a Page sit. A kind of Page has one, or none when it only runs.

- :class:`List` (:mod:`.list`): one below the other, in the order they have in the space. All of
  them, or as many as are looked at.
- :class:`Layout` (:mod:`.layout`): rows, which the Page keeps. :func:`reflow` lays them out by how
  wide the Page is.
- :class:`Arrangement` (:mod:`.base`): what each of them says, and what is asked of them.
- :class:`ArrangementRef` (:mod:`.ref`): the Blocks as the browser gets and changes them.

For an arrangement of your own, the rules that ``Layout`` keeps its rows by, each a term: ``Held``,
``Named``, ``Placed``, ``Problem``, ``Reflowed``, ``Shown`` and ``Without``. As
functions they are in :mod:`.rows`, with the shape of a row.

Behind them:

- :mod:`.window`: what is loaded of a lazy List.
- :mod:`.changes`: the fewest changes from one list to another.
"""

from .base import Arrangement
from .layout import Layout, LayoutState, reflow
from .list import List
from .ref import ArrangementRef
from .rows import Held, Named, Placed, Problem, Reflowed, Shown, Without
from .window import Window


__all__ = [
    "Arrangement",
    "ArrangementRef",
    "Held",
    "Layout",
    "LayoutState",
    "List",
    "Named",
    "Placed",
    "Problem",
    "Reflowed",
    "Shown",
    "Window",
    "Without",
    "reflow",
]
