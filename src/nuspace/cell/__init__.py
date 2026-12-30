"""Any Cell as a window shows it. All is read, nothing runs, and no Spec is loaded.

- :mod:`.look`: what a Cell is called, what it is, and where.
- :mod:`.branch`: the children of a Cell, some at a time.
- :mod:`.move`: moving one.
- :mod:`.pages`: the Pages one can move to.
- :mod:`.runs`: how the last Run of each Cell does.
- :mod:`.show`: the Cell that is open.
- :mod:`.refs`: where all of it is drawn.
"""

from .branch import STEP, branch, show_more
from .look import follow_looks, look, trail
from .move import move
from .pages import list_pages
from .refs import CellRef, CellsRef, RunsRef
from .runs import follow_runs
from .show import show


__all__ = [
    "STEP",
    "CellRef",
    "CellsRef",
    "RunsRef",
    "branch",
    "follow_looks",
    "follow_runs",
    "list_pages",
    "look",
    "move",
    "show",
    "show_more",
    "trail",
]
