"""nuspace: a tree of cells, and what can be done with it. Cells hold programs, and ``run`` runs one."""

from nuspace.cell import Cell
from nuspace.cell.ops import (
    add,
    attach,
    del_attribute,
    detach,
    edit,
    make,
    set_attribute,
    set_content,
)
from nuspace.errors import Exists, Missing, NuspaceError, Refused, Unbuildable
from nuspace.run import Here, run
from nuspace.spec import Spec, find_spec
from nuspace.store import ROOT, Space, init_space


__all__ = [
    "ROOT",
    "Cell",
    "Exists",
    "Here",
    "Missing",
    "NuspaceError",
    "Refused",
    "Space",
    "Spec",
    "Unbuildable",
    "add",
    "attach",
    "del_attribute",
    "detach",
    "edit",
    "find_spec",
    "init_space",
    "make",
    "run",
    "set_attribute",
    "set_content",
]
