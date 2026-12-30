"""What the parts of a class line are: each says what a Page can do, never how its Blocks run.

- :class:`Mixin`: one part, as ``List``, ``Add`` or ``Scroll``.
- :class:`Category`: what the parts of one kind have in common, and say together before the first Block.
- :func:`in_window`: whether somebody looks at all.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

import nu
import nustd.ui as ui


if TYPE_CHECKING:
    from .executors import Executor
    from .refs import PageRunRef


__all__ = ["Category", "Mixin", "in_window"]


def in_window() -> nu.Bool:
    """Whether the Page runs in a window. If not it only runs its Blocks, as for a program that began it."""
    return nu.FabricRef(ui.Session).exists()


class Mixin:
    """One part of a class line. All it can say is here, and none of it calls ``super()``.

    Each class of a line that defines one of these itself is asked, the base first.
    """

    @classmethod
    def reactions(cls, ref: PageRunRef) -> list[nu.Nu]:
        """What it does while a window shows the Page: terms that go on side by side, each kept on its own."""
        return []

    @classmethod
    def around(cls, program: nu.Nu, *, window: bool) -> nu.Nu:
        """The program inside what this part needs around it, as a store of its own. Also without a window."""
        return program

    @classmethod
    def check(cls, executor: Executor) -> None:
        """Refuse a class line that this part can't be in, with a ``TypeError``."""


class Category(Mixin):
    """What the parts of one category share. It has a ``category``, and they are built on it."""

    category: ClassVar[str] = ""

    @classmethod
    def enable(cls, ref: PageRunRef) -> nu.Nu:
        """Say in one go what the parts in the line have the browser do. Once, before the first Block shows."""
        return nu.Noop()
