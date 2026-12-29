"""What fails in one part of a program is printed where the space runs, and ends nothing else.

- :func:`logged`: one ask. It is over, and whoever hears them goes on.
- :func:`kept`: a part that goes on for as long as the program does. It begins again.
"""

from __future__ import annotations

import nu
from nucell.run import Here
from nucell_std.orchestration import keep


__all__ = ["kept", "logged"]


def _told(what: str, error: nu.Ref) -> nu.Nu:
    """Print it, but not that the window has gone: nobody waits for it, and the program is about to end."""
    who = nu.Fallback(Here.path, Here.cell)
    # Not one of its kinds, such as a refused connection: those come from what the program does itself.
    gone = nu.Object(nu.Type(nu.GetAttr(error, "exception"))).is_(ConnectionError)
    return nu.IfDo(nu.Not(gone), nu.print(who, what, error, file=nu.STDERR))


def logged(ask: nu.Nu) -> nu.Nu:
    """``ask``, with what it raises printed."""
    return nu.TryCatch(ask, catch=lambda error: _told("could not do it:", error))


def kept(part: nu.Nu) -> nu.Nu:
    """``part``, with what it raises printed, and run again after a wait that gets longer.

    What it listens for is lost while it waits, so put :func:`logged` around each ask in it.
    """

    def failed(error: nu.Ref) -> nu.Nu:
        return _told("failed in a part, which begins again:", error) >> nu.Raise(error)

    return keep(nu.TryCatch(part, catch=failed))
