"""What every facet stands on: the bound ref, the prop write, the command op and the value check."""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

import nu
from nustd.ui.core import Send, Write


if TYPE_CHECKING:
    from nu.lang import Nu, StrArg
    from nustd.ui.core import Ref


__all__ = ["Command", "Facet", "one_of"]


class Facet:
    """One category's terms on a PlaneRef, built with that category's wire names."""

    __slots__ = ("_ref",)

    def __init__(self, ref: Ref) -> None:
        self._ref = ref

    def _write(self, props: dict[str, object]) -> Nu:
        """Write props by key, each replaced whole; the ones left out keep their value."""
        return Write(self._ref, nu.Dict.of(**props))


class Command(Send):
    """A plane command: ships the namespaced op its class names, not the class name.

    nustd derives a Send's op from its class name in snake_case, which
    cannot spell ``viewport.scroll_to``; ``_op`` says the wire name whole.
    """

    #: The wire name this command ships as, ``<category>.<member>``.
    _op: ClassVar[str] = ""

    def _frame_op(self) -> object:
        return self._op


def one_of(value: StrArg, choices: tuple[str, ...], what: str) -> Nu:
    """``value`` is one of ``choices``, checked when it runs.

    Raises:
        ValueError: It is not.
    """
    known = nu.List.of(*choices).contains(value)
    return nu.Ensure(
        known, f"a {what} is ", ", ".join(choices), ", not ", value, exc_cls=ValueError
    )
