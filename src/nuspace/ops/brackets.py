"""The brackets: ``nuspace.atomic`` and ``nuspace.bracketed``. Ops carry none, the caller brackets.

- :func:`atomic` is ``nustd.kv.atomic``, re-exported: for code without
  flows. It finds the stores from the refs the term touches and brackets
  only those: a transaction on the one it writes, a snapshot on each it only
  reads, so a key read from Space inside a State write works. A
  read-only term gets snapshots only. Retried on conflict. A term writing
  two stores raises when it runs, before it writes: two stores are two commits.
- :func:`bracketed` is ``nustd.kv.atomic_steps``: for a program written as
  flows, a bracket around each step that touches a store, so none is held
  across a wait.

There is no snapshot bracket of its own: ``atomic`` opens one for a term
that only reads.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nustd.kv
from nustd.kv import atomic


if TYPE_CHECKING:
    import nu


__all__ = ["atomic", "bracketed"]


def bracketed(term: nu.Nu) -> nu.Nu:
    """``term`` with a bracket around each of its steps that touches a store.

    A snapshot around a step that only reads, a transaction around one that
    writes, nothing around one that touches no store. A loop, a wait or a
    subscription gets a bracket per step. Brackets already in the term are kept.

    An op is itself a flow (its checks and writes in a ``>>``), so each of its
    steps lands in a commit of its own. For one commit, put :func:`atomic`
    around the op.
    """
    return nustd.kv.atomic_steps(term)
