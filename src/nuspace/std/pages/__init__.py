"""Kinds of Pages, one module each: its class line, its Spec and its Recipe."""

from .board import BOARD, BOARD_RECIPE, Board
from .chat import CHAT, CHAT_RECIPE, Chat
from .doc import DOC, DOC_RECIPE, Doc
from .list import LIST, LIST_RECIPE, List


__all__ = [
    "BOARD",
    "BOARD_RECIPE",
    "CHAT",
    "CHAT_RECIPE",
    "DOC",
    "DOC_RECIPE",
    "LIST",
    "LIST_RECIPE",
    "RECIPES",
    "SPECS",
    "Board",
    "Chat",
    "Doc",
    "List",
]


SPECS = (DOC, BOARD, LIST, CHAT)

#: In the order the menu shows them.
RECIPES = (DOC_RECIPE, BOARD_RECIPE, LIST_RECIPE, CHAT_RECIPE)
