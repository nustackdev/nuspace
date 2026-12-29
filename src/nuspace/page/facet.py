"""What refs are written with.

- :class:`Command`: ships an op with a dot in its name.
- :class:`Facet`: one part of a :class:`~.refs.PageRunRef`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from nustd.ui.core import Send


if TYPE_CHECKING:
    from nustd.ui.core import Ref


__all__ = ["Command", "Facet"]


class Command(Send):
    """Ships the op named in ``_op``, which may have a dot in it, and not the name of its class."""

    _op: ClassVar[str] = ""

    def _frame_op(self) -> object:
        return self._op


class Facet:
    """The terms of one category. Its names on the wire are ``<category>.<member>``."""

    __slots__ = ("_ref",)

    def __init__(self, ref: Ref) -> None:
        self._ref = ref
