"""The live indexes' sets: what the dispatcher folds over, made where missing.

``Space.run_indexes.live`` lists the runs asked for and not ended. The ops
write it and the dispatcher trusts it, so it is the kernel's to make: the
kernel's init (:func:`~.driver.init`) runs :func:`init_live` in its own
commit, after core's; reap runs it again when it has to clear ``live``
after its ends failed.
"""

from __future__ import annotations

import nu
from nuspace.shapes import Space


__all__ = ["init_live"]


def init_live() -> nu.Nu:
    """The run indexes' live sets, made where missing. Bare: the caller brackets it.

    Safe on every open: what is there is left as it is.
    """
    idx = Space.run_indexes
    return idx.live.init(nu.Dict.create()) >> idx.live_by_node.init(nu.Dict.create())
