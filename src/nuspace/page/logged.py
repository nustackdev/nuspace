"""``logged``: an ask that could not be done says so where the space runs, and ends nothing."""

from __future__ import annotations

import nu
from nucell.run import Here


__all__ = ["logged"]


def logged(ask: nu.Nu) -> nu.Nu:
    """``ask``, with what it raises printed. An error in one arm of a program would end all of it.

    Not printed when the window has gone: nobody waits for it, and the program is about to end.
    """
    who = nu.Fallback(Here.path, Here.cell)
    heard = nu.TryCatch(ask, errors=ConnectionError, catch=nu.Noop())
    return nu.TryCatch(
        heard, catch=lambda error: nu.print(who, "could not do it:", error, file=nu.STDERR)
    )
