"""Cells: reaching one, reading it, finding others from it, and changing them.

- :mod:`.cell`: the ``Cell``.
- :mod:`.walk`: from an id or a path to a cell, and up to the top.
- :mod:`.find`: selectors.
- :mod:`.ops`: the changes. It uses the ones above, and none of them uses it.
"""

from .cell import Cell
from .ops import (
    add,
    attach,
    del_attribute,
    detach,
    edit,
    make,
    set_attribute,
    set_content,
)


__all__ = [
    "Cell",
    "add",
    "attach",
    "del_attribute",
    "detach",
    "edit",
    "make",
    "set_attribute",
    "set_content",
]
