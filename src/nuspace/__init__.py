"""nuspace: a tree of cells, and what can be done with it. It keeps data and runs nothing."""

from nuspace.cell import Cell
from nuspace.errors import Exists, Missing, NuspaceError, Refused
from nuspace.ops import add, attach, del_attribute, detach, edit, make, set_attribute
from nuspace.store import ROOT, Space, init_space


__all__ = [
    "ROOT",
    "Cell",
    "Exists",
    "Missing",
    "NuspaceError",
    "Refused",
    "Space",
    "add",
    "attach",
    "del_attribute",
    "detach",
    "edit",
    "init_space",
    "make",
    "set_attribute",
]
