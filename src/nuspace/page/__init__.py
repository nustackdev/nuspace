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
- :mod:`.recipe`: ``add``, and what the Recipes of Pages and Blocks are made with.
- :mod:`.params`: ``params`` and ``on_params``, for a Block.
- :mod:`.is_page`: ``is_page``, whether a Cell is one.
- :mod:`.failing`: ``logged``, for what is asked of a program and may fail.

Behind them:

- :mod:`.refs`: where Pages and Blocks draw. The parts of it are with their category.
- :mod:`.places`: the rules that give a place to draw.
- :mod:`.follow`: the nodes of Runs, with their state and error.
- :mod:`.blocks`: the Blocks of the Page a program is in.
"""

from . import arrangement, membership, viewport
from .base import Page
from .failing import logged
from .is_page import is_page
from .params import on_params, params
from .recipe import add, made, put
from .refs import PageRunRef


__all__ = [
    "Page",
    "PageRunRef",
    "add",
    "arrangement",
    "is_page",
    "logged",
    "made",
    "membership",
    "on_params",
    "params",
    "put",
    "viewport",
]
