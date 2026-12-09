"""Stand-ins for web's term in ``local.run``'s web arm: each ends after a while, as a lost web would.

Module level, so a worker unpickles them by reference.
"""

from __future__ import annotations

import nu


def ends_after(seconds: float, root: nu.Nu) -> nu.Nu:
    """A web that serves ``seconds`` on ``root``, then ends on its own."""
    del root
    return nu.Delay(seconds)


def exits(code: int, root: nu.Nu) -> nu.Nu:
    """A kernel whose worker dies at once with ``code``, as a crash would."""
    from _support.actions import Crash

    del root
    return nu.let(lambda _: nu.Noop(), _=Crash(code))


def refused(root: nu.Nu) -> nu.Nu:
    """A driver refused as it starts: another one runs."""
    from nuspace.errors import Refused

    del root
    return nu.raise_(Refused, "a kernel of this space runs on elsewhere")


def raises(root: nu.Nu) -> nu.Nu:
    """A driver whose term fails as it starts, its worker fine: a broken space."""
    del root
    return nu.raise_(ValueError, "store is corrupt")


def returns(root: nu.Nu) -> nu.Nu:
    """A driver whose term ends without an error."""
    del root
    return nu.Noop()
