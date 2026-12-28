"""Pages and their Blocks.

A Page is a cell with the class ``page`` and the Spec ``nuspace.page``, a Block
is a child of it with the class ``block`` and any Spec.

- :mod:`.program`: the Spec ``page``.
- :mod:`.recipe`: ``add``, and what the Recipes of Pages and Blocks are made with.
- :mod:`.refs`: where they draw, ``PageRunRef`` and ``BlockRunRef``.
- :mod:`.shapes`: what is kept of them, and ``params`` and ``on_params`` for a Block.
- :mod:`.place`: the rules that give a place to draw.
- :mod:`.follow`: the nodes of Runs, with their state and error.
- :mod:`.logged`: for what is asked of a program and may fail.
- :mod:`.session`: a window, reached from another process.
"""

from .follow import follow
from .logged import logged
from .place import page_rules
from .program import PAGE
from .recipe import add, made, put
from .refs import BlockRunRef, Command, PageRunRef, PagesRef, here
from .session import ConnectedSession
from .shapes import Opened, PageState, on_params, params


__all__ = [
    "PAGE",
    "BlockRunRef",
    "Command",
    "ConnectedSession",
    "Opened",
    "PageRunRef",
    "PageState",
    "PagesRef",
    "add",
    "follow",
    "here",
    "logged",
    "made",
    "on_params",
    "page_rules",
    "params",
    "put",
]
