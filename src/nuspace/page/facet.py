"""What refs are written with.

- :class:`Command`: ships an op with a dot in its name.
- :class:`Facet`: one part of a :class:`~.refs.PageRunRef`.
- :class:`Tells`: a ref whose node tells the person what was refused.
- :func:`one_of`: a check of a value that is one of a few.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

import nu
from nustd.ui.core import Send, Write


if TYPE_CHECKING:
    from nustd.ui.core import Ref


__all__ = ["Command", "Facet", "Tells", "one_of"]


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

    def _write(self, props: dict[str, object]) -> nu.Nu:
        """Write these by their names. What isn't among them stays as it is."""
        return Write(self._ref, nu.Dict.of(**props))


class Refused(Command):
    """Tells the person that what they asked for was not done."""

    _op = "refused"
    _payload_fields = ("error",)


class Tells:
    """A ref whose node can tell the person something, wherever they are in the window."""

    def refused(self, error: nu.StrArg) -> nu.Nu:
        """Tell the person that something was not done, and why."""
        return Refused(self, error)


def one_of(value: nu.StrArg, known: tuple[str, ...], what: str) -> nu.Nu:
    """Refuse a ``value`` that is none of ``known``, when it runs. ``what`` it is, for the error.

    Raises:
        ValueError: It is none of them.
    """
    return nu.Ensure(
        nu.List(list(known)).contains(value),
        *(f"a {what} is one of {', '.join(known)}, not ", value),
        exc_cls=ValueError,
    )
