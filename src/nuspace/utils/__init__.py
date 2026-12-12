"""Internal pieces the rest of nuspace shares. Never re-exported at the top.

Generic nu-level definitions kept out of the files that use them, many
waiting to move into nu itself, so this package should shrink over time:

- :mod:`.interactions`: :class:`MintId` (run time ids).
- :mod:`.names`: :func:`~.names.generated_name`, ``quiet-breeze-k3XaPq``.
- :mod:`.placement`: putting an id before or after an anchor, or at the end.
- :mod:`.reads`: :func:`keys_of`, a mapping's keys or ``[]`` when absent.

What the ops share, imported by module, not from here (they read
:mod:`nuspace.shapes`, which reads this package):

- :mod:`.checks`: the checks an op makes before it writes, and two guarded
  writes.
- :mod:`.fabrics`: :data:`~.fabrics.GetFabricsList`, the fabrics a built
  term uses.
- :mod:`.strips`: columns side by side at shares, their checks and rules
  (the plane layout's strips and the desks' columns).
- :mod:`.tree`: the walks node ops and places make, up to root and along a chain.
- :mod:`.watch`: :func:`~.watch.follow_chain`, a pass whenever a chain of ids moves.

Brackets are not here: every caller uses ``nuspace.atomic`` (one commit, or
one consistent read, on the stores a term touches) or ``nuspace.bracketed``.
"""

from __future__ import annotations

from .interactions import MintId, mint_ordered_id
from .placement import anchor_of, place
from .reads import keys_of


__all__ = [
    "MintId",
    "anchor_of",
    "keys_of",
    "mint_ordered_id",
    "place",
]
