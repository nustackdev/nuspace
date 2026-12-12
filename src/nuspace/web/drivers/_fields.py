"""The web device's own nu interactions: small reads over plain values, kept out of the feed files.

A pane's URL and a link's icon, what the ops build links with, are
:mod:`nuspace.web.ops.urls`.

- :data:`ErrorType`, :data:`ErrorMessage`: a caught error's type name and
  its message, what a toast says.
- :class:`EventField`: one field off a browser event, strict.

Safe for a worker to import: nothing here pulls in a server.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING

import nu
from nu.lang import ScalarQuery


if TYPE_CHECKING:
    from collections.abc import Callable

    from nu.lang.runtime import Runtime


__all__ = [
    "ErrorMessage",
    "ErrorType",
    "EventField",
]


def _exception(error: object) -> BaseException | None:
    """The live exception a ``TryCatch`` bound, when it bound one."""
    held = getattr(error, "exception", None)
    return held if isinstance(held, BaseException) else None


@nu.host
def ErrorType(error: object) -> str:  # noqa: N802
    """``ErrorType(err)``: the class name of a caught error, ``Missing``, ``Refused``, ``KeyError``."""
    held = _exception(error)
    return type(held).__name__ if held is not None else "Error"


@nu.host
def ErrorMessage(error: object) -> str:  # noqa: N802
    """``ErrorMessage(err)``: a caught error's message, as ``str(exc)`` says it."""
    held = _exception(error)
    return str(held) if held is not None else str(error)


# --- Events ----------------------------------------------------------------------------


def _ids(held: object) -> bool:
    return isinstance(held, list) and all(isinstance(i, str) for i in held)


#: What :class:`EventField` checks a field against: a test and what it says.
_KINDS: dict[str, tuple[Callable[[object], bool], str]] = {
    "str": (lambda v: isinstance(v, str), "a string"),
    "bool": (lambda v: isinstance(v, bool), "a bool"),
    "dict": (lambda v: isinstance(v, dict), "a dict"),
    "ids": (_ids, "a list of ids"),
    "dicts": (
        lambda v: isinstance(v, list) and all(isinstance(i, dict) for i in v),
        "a list of dicts",
    ),
    # An anchor may be left out: it reads "", the end.
    "anchor": (lambda v: v is None or isinstance(v, str), "an id"),
}


class EventField(ScalarQuery):
    """One field off a browser event, strict: present and of the kind asked, or a raise.

    A malformed event never runs an op on a guess: its guard toasts the
    raise like any other failure.

    Args:
        row: The event.
        field: The field's name.
        kind: ``"str"``, ``"bool"``, ``"dict"``, ``"dicts"`` (a list of
            dicts), ``"ids"`` (a list of strings) or ``"anchor"`` (a
            string, or absent for ``""``).

    Raises:
        ValueError: The field is absent or of another kind. At build, a
            kind none of these.
    """

    def __init__(self, row: nu.Nu, field: str, kind: str) -> None:
        if kind not in _KINDS:
            msg = f"EventField kind {kind!r} is none of {sorted(_KINDS)}"
            raise ValueError(msg)
        super().__init__(row)
        self.field = field
        self.kind = kind

    def _read(self, row: object) -> object:
        field, kind = self.field, self.kind
        test, what = _KINDS[kind]
        held = row.get(field) if isinstance(row, Mapping) else None
        if not test(held):
            msg = f"malformed event: {field!r} must be {what}, got {held!r}"
            raise ValueError(msg)
        if kind == "anchor":
            return held or ""
        return list(held) if isinstance(held, list) else held

    def _compile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        (row,) = children

        def thunk(rt: Runtime) -> object:
            return self._read(row(rt))

        return thunk

    def _acompile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        (row,) = children

        async def athunk(rt: Runtime) -> object:
            return self._read(await row(rt))

        return athunk
