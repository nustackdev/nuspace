"""Pages and their Blocks, and what more of them are written with.

A Page is a Cell with the class ``page`` and the Spec of a kind, a Block is a child of it with the
class ``block`` and any Spec.

A kind of Page is a class line, built into a Spec::

    from nuspace.page import Page, arrangement, made, membership, viewport

    class Doc(Page, arrangement.Layout, membership.Add, membership.Remove, viewport.Scroll):
        pass

    DOC = Doc.spec("doc", "0.1.0")

    def new_doc():
        return made("doc", cls=["page", "mp-proc"], spec="mine.doc", version=DOC.version)

- :mod:`.base`: ``Page``, and how a line becomes a program.
- :mod:`.arrangement`: where the Blocks sit.
- :mod:`.membership`: which Blocks there are.
- :mod:`.viewport`: how far it is scrolled, and how big it is on the screen.
- :mod:`.executors`: how they run.
- :mod:`.view`: how wide a Page is, and what is around its Blocks.
- :mod:`.blocks`: ``blocks``, ``all_blocks`` and ``on_blocks_change``, the Blocks of the Page a program is in.
- :mod:`.category`: ``Category``, ``Mixin`` and ``in_window``, for a part of a class line of your own.
- :mod:`.refs`: ``here``, the place of the Page a program is in. A program with no class line draws on
  that, inside ``follow_blocks``.
- :mod:`.recipe`: ``add``, and what the Recipes of Pages and Blocks are made with.
- :mod:`.params`: ``params`` and ``on_params``, for a Block.
- :mod:`.is_page`: ``is_page``, whether a Cell is one.
- :mod:`.failing`: ``logged``, for what is asked of a program and may fail.

Behind them:

- :mod:`.places`: the rules that give a place to draw.
- :mod:`.follow`: the nodes of Runs, with their state and error.
"""

from . import arrangement, executors, membership, viewport
from .base import Page
from .blocks import all_blocks, blocks, follow_blocks, is_block, on_blocks_change
from .category import Category, Mixin, in_window
from .failing import logged
from .is_page import is_page
from .params import on_params, params
from .recipe import add, made, put, spec_args
from .refs import PageRunRef, here
from .view import FRAMES, WIDTHS


__all__ = [
    "FRAMES",
    "WIDTHS",
    "Category",
    "Mixin",
    "Page",
    "PageRunRef",
    "add",
    "all_blocks",
    "arrangement",
    "blocks",
    "executors",
    "follow_blocks",
    "here",
    "in_window",
    "is_block",
    "is_page",
    "logged",
    "made",
    "membership",
    "on_blocks_change",
    "on_params",
    "params",
    "put",
    "spec_args",
    "viewport",
]
