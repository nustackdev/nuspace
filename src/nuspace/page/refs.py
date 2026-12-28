"""What a Page draws, as refs: ``pages/<run>`` for a Page, ``pages/<run>/<run>`` for a Block in it.

Names on the wire are ``<category>.<member>``, and so are the parts of a
:class:`PageRunRef`: ``page.arrangement.show_rows(...)``, ``page.membership.on_add()``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

import nu
import nustd.ui as ui
from nucell.run import Here
from nustd.ui.core import Changed, Emits, Send, Write


if TYPE_CHECKING:
    from nustd.ui.core import Ref


__all__ = [
    "Arrangement",
    "BlockRunRef",
    "Command",
    "Membership",
    "PageRunRef",
    "PagesRef",
    "here",
]


class Command(Send):
    """Ships the op named in ``_op``, which may have a dot in it, and not the name of its class."""

    _op: ClassVar[str] = ""

    def _frame_op(self) -> object:
        return self._op


class Added(Command):
    """Answers an add: the Block that ``token`` became, or why there is none."""

    _op = "membership.added"
    _payload_fields = ("token", "block", "error")


class _Facet:
    """The terms of one category."""

    __slots__ = ("_ref",)

    def __init__(self, ref: Ref) -> None:
        self._ref = ref


class Arrangement(_Facet):
    """How the Blocks of a Page sit."""

    __slots__ = ()

    def show_rows(self, rows: nu.ListArg[dict]) -> nu.Nu:
        """Show these rows, all of them: ``{"kind": "block", "block": <id>}`` each."""
        return Write(self._ref, nu.Dict.of(**{"arrangement.rows": rows}))


class Membership(_Facet):
    """Which Blocks a Page holds."""

    __slots__ = ()

    def on_add(self) -> Changed:
        """A new Block is asked for: ``{token, recipe, after}``, ``after`` the Block above it or ``None`` for the top."""
        return Changed(self._ref, "membership.add")

    def on_remove(self) -> Changed:
        """Blocks are to go: ``{blocks}``."""
        return Changed(self._ref, "membership.remove")

    def on_restore(self) -> Changed:
        """Blocks that were removed are to come back: ``{blocks}``."""
        return Changed(self._ref, "membership.restore")

    def added(self, token: nu.StrArg, *, block: nu.StrArg = "", error: nu.StrArg = "") -> nu.Nu:
        """Answer an add, with one of the two."""
        return Added(self._ref, token, block, error)


class BlockRunRef(ui.DictCollectionRef):
    """The place of one Run of a Block. It may hold any ui."""

    _wire_type: ClassVar[str] = "BlockRun"


class PageRunRef(Emits, ui.DictCollectionRef):
    """The place of one Run of a Page: a :class:`BlockRunRef` for each Run of a Block, by the id of the Run."""

    _wire_type: ClassVar[str] = "PageRun"

    @classmethod
    def slot(cls, **props: object) -> nu.shape.Slot:
        """Declare one."""
        return super().slot(BlockRunRef, **props)

    @property
    def arrangement(self) -> Arrangement:
        """How the Blocks sit."""
        return Arrangement(self)

    @property
    def membership(self) -> Membership:
        """Which Blocks it holds."""
        return Membership(self)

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
