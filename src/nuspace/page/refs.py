"""What a Page draws, as refs: ``pages/<run>`` for a Page, ``pages/<run>/<run>`` for a Block in it.

Names on the wire are ``<category>.<member>``, and so are the parts of a
:class:`PageRunRef`: ``page.arrangement.show_rows(...)``, ``page.view.set(...)``.
Each part is in the package of its category.
"""

from __future__ import annotations

from typing import ClassVar

import nu
import nustd.ui as ui
from nucell.run import Here
from nustd.ui.core import Changed, Emits

from .arrangement import ArrangementRef
from .facet import Tells
from .membership import MembershipRef
from .view import ViewRef
from .viewport import ViewportRef


__all__ = [
    "BlockRunRef",
    "PageRunRef",
    "PagesRef",
    "here",
]


class BlockRunRef(ui.DictCollectionRef):
    """The place of one Run of a Block. It may hold any ui."""

    _wire_type: ClassVar[str] = "BlockRun"


class PageRunRef(Tells, Emits, ui.DictCollectionRef):
    """The place of one Run of a Page: a :class:`BlockRunRef` for each Run of a Block, by the id of the Run."""

    _wire_type: ClassVar[str] = "PageRun"

    @classmethod
    def slot(cls, **props: object) -> nu.shape.Slot:
        """Declare one."""
        return super().slot(BlockRunRef, **props)

    @property
    def arrangement(self) -> ArrangementRef:
        """How the Blocks sit."""
        return ArrangementRef(self)

    @property
    def membership(self) -> MembershipRef:
        """Which Blocks it holds."""
        return MembershipRef(self)

    @property
    def viewport(self) -> ViewportRef:
        """How far it is scrolled, and how big it is on the screen."""
        return ViewportRef(self)

    @property
    def view(self) -> ViewRef:
        """How wide it is, and what is around its Blocks."""
        return ViewRef(self)

    def on_block_restart(self) -> Changed:
        """A Block is to run again: ``{block}``."""
        return Changed(self, "block.restart")


class PagesRef(Emits, ui.DictCollectionRef):
    """The Runs of all open Pages of a window: a :class:`PageRunRef` each, by the id of the Run."""

    _wire_type: ClassVar[str] = "Pages"

    @classmethod
    def slot(cls, **props: object) -> nu.shape.Slot:
        """Declare one."""
        return super().slot(PageRunRef, **props)

    def on_page_restart(self) -> Changed:
        """A Page is to run again: ``{page}``."""
        return Changed(self, "page.restart")


class _Drawn(nu.Shape):
    pages = PagesRef.slot()


def here() -> PageRunRef:
    """The place of the Page whose program this is in."""
    return _Drawn.pages[Here.run]
