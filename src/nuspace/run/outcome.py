"""``Outcome``: how a body ended, noted for what comes after it."""

from __future__ import annotations

import traceback
from contextlib import contextmanager
from typing import TYPE_CHECKING

import nu


if TYPE_CHECKING:
    from collections.abc import Iterator

    from nu.lang.runtime import Context


__all__ = ["Outcome"]


#: The most that is kept of an error.
_LONGEST = 1000


def _text(error: Exception) -> str:
    """The type and the message. The name of the type alone when the error can't be put into words."""
    try:
        text = "".join(traceback.format_exception_only(error)).strip()
    except Exception:
        text = type(error).__name__
    return text if len(text) <= _LONGEST else text[: _LONGEST - 3] + "..."


class Outcome(nu.Bracket):
    """Runs its body and notes how that went in the frame of a Shape. The body yields and raises as it is.

    The slot ``exit`` is set to ``ok``, or to ``failed`` with the text of the
    error in ``error``. A body that is cancelled sets nothing, so begin with
    that. It is Python, as no nu flow is told of a cancel.
    """

    def __init__(self, body: nu.Nu, noted: type[nu.Shape]) -> None:
        super().__init__(body)
        self._noted = noted

    @contextmanager
    def _open(self, ctx: Context) -> Iterator[Context]:
        noted = ctx.get(dict, self._noted)
        try:
            yield ctx
        except Exception as error:
            noted.update(exit="failed", error=_text(error))
            raise
        noted["exit"] = "ok"
