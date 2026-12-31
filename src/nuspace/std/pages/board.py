"""The board: a document as wide as a dashboard."""

from __future__ import annotations

from ._recipe import page_recipe
from .doc import Doc


__all__ = ["BOARD", "BOARD_RECIPE", "Board"]


class Board(Doc):
    """A document at the width of a dashboard, with room for some Blocks side by side."""

    width = "board"


BOARD = Board.spec("board", "0.1.0")

BOARD_RECIPE = page_recipe(
    BOARD,
    "A wide page, for blocks side by side.",
    title="Board",
    icon="lucide:layout-dashboard",
    tags=("page",),
)
