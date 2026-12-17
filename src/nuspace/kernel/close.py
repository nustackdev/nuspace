"""Close: as a kernel stops cleanly, what it started and left live ends interrupted, so reap sees only crashes.

The last step of the kernel's driver, in its ``finally``, while
the stores and the pool are still bound. By then the dispatcher's folds
are cancelled and drained: every arm has let its carrier go, leaving its
Run's record to this. Every top-level Run still ``running``, and every
live Run below it, is ended ``interrupted`` with :data:`CLOSED`, in one
commit; the guarded ends skip one ended meanwhile.

Asks stay: a Run ``pending`` (never started: an arm cancelled before its
first commit, an ask landing as the kernel stops; or mid restart) is left
live for the next kernel to start (:func:`.records.end_started`).

A body still finishing on a carrier meanwhile finds its attempt ended and
keeps that end.

Walks the live indexes only, never history: O(what is live). Never blocks
a close: should the commit fail, that is reported on stderr, the records
are left live, and the next kernel's reap ends them.
"""

from __future__ import annotations

import nu
from nu.core.io import STDERR
from nuspace.ops.brackets import atomic
from nuspace.shapes import EXIT_INTERRUPTED

from .records import end_started, error_text


__all__ = ["CLOSED", "close"]


#: The error a Run live at a clean close is ended with.
CLOSED = "Kernel closed"


def close() -> nu.Nu:
    """End what the kernel started and left live ``interrupted``, with :data:`CLOSED`. Asks stay.

    One commit, its raise reported. Cost: O(what is live).
    """

    def failed(err: nu.Nu) -> nu.Nu:
        return nu.Print(
            STDERR, "nuspace close: could not end what was live: ", error_text(err), sep=""
        )

    return nu.TryCatch(atomic(end_started(EXIT_INTERRUPTED, CLOSED)), catch=failed)
