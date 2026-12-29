"""The Blocks of the Page whose program this is in: its children with the class ``block``."""

from __future__ import annotations

import nu
from nucell.cell import Cell, Cells
from nucell.combiners import children_by_class
from nucell.run import Here


__all__ = ["blocks", "on_blocks_change"]


def blocks() -> Cells:
    """All of them, in the order nucell keeps."""
    return children_by_class(Cell.from_id(Here.cell), ["block"])


def on_blocks_change() -> nu.Nu:
    """Told when one comes or goes."""
    # Also when a child becomes a Block or stops being one, which its parent isn't told of.
    return nu.OnAny(Cell.from_id(Here.cell).on_children_change(), Cells.on_by_class_change("block"))
