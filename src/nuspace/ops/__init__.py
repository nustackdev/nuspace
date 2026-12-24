"""What can be done to a space. Every op is a term with its own commit.

- :mod:`.node`: ``make``, ``edit``, ``set_attribute`` and ``del_attribute`` change a cell itself.
- :mod:`.entry`: ``attach`` and ``detach`` change where it is.
- :mod:`.content`: ``set_content`` gives a cell its Spec, version and args.
- :mod:`.add`: a new cell, set up and attached.
- :mod:`.rules`: what they share.

An op checks and writes in one commit. Several inside another ``atomic`` are
one commit too. A refused one raises one of :mod:`nuspace.errors` and nothing
is written.

Cells are given by id or as a :class:`~nuspace.cell.Cell`. Arguments are read
once, before anything is written. One that reads NULL is refused.
"""

from .add import add
from .content import set_content
from .entry import attach, detach
from .node import del_attribute, edit, make, set_attribute


__all__ = [
    "add",
    "attach",
    "del_attribute",
    "detach",
    "edit",
    "make",
    "set_attribute",
    "set_content",
]
