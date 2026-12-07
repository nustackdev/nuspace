"""What the ops share: the checks they make before they write, and one guarded write.

An op reads what decides it inside its term, so under ``nuspace.atomic`` a
check and the write it guards land in one commit. Each check is one or two
point reads and raises, never writes. The error says why
(:mod:`nuspace.errors`) and names the id or key, so a caller, a person or
an agent, sees what was refused.

Every argument is a term: a literal and a term take one path, and a
check raises when it runs.

One write ops share: :func:`when` (a write only for a value that is not
``""``).

Node checks (:func:`node_known`, :func:`node_live`, :func:`a_plane`,
:func:`name_spelled`, :func:`name_free`, :func:`anchored`,
:func:`not_root`) read the node store and its indexes; a node's kind names
it in a message.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
from nu.lang import UNSET, Unset
from nuspace.errors import Ended, Exists, Missing, Refused, Removed
from nuspace.shapes.node import CELL, PLANE, ROOT
from nuspace.shapes.run import EXITS
from nuspace.shapes.space import Space

from .interactions import InNameChars


if TYPE_CHECKING:
    import nustd.kv


__all__ = [
    "a_plane",
    "anchored",
    "exit_known",
    "kind_of",
    "live",
    "name_free",
    "name_spelled",
    "node_known",
    "node_live",
    "not_ended",
    "not_root",
    "row_known",
    "text",
    "when",
]


def text(*parts: object) -> object:
    """A message from parts, any of them a term."""
    out = nu.Str(parts[0])
    for part in parts[1:]:
        out = out + nu.Str(part)
    return out


def row_known(rows: nustd.kv.DictRef, id: nu.StrArg, what: str) -> nu.Nu:
    """``id`` has a row in ``rows``.

    Raises:
        Missing: No row with that id.
    """
    return nu.RaiseIf(rows.contains(id).not_(), "no ", what, " ", id, exc_cls=Missing)


def live(rows: nustd.kv.DictRef, id: nu.StrArg, what: str) -> nu.Nu:
    """``id`` has a row in ``rows`` and it is not removed. Two point reads.

    Raises:
        Missing: No row with that id.
        Removed: The row is removed.
    """
    return row_known(rows, id, what) >> nu.RaiseIf(
        rows[id].removed_at.exists(), what, " ", id, " is removed", exc_cls=Removed
    )


def not_ended(rows: nustd.kv.DictRef, id: nu.StrArg, what: str) -> nu.Nu:
    """``id`` has a row in ``rows`` and it has not ended.

    Raises:
        Missing: No row with that id.
        Ended: It already ended.
    """
    return row_known(rows, id, what) >> nu.RaiseIf(
        rows[id].ended_at.exists(), what, " ", id, " already ended", exc_cls=Ended
    )


def exit_known(exit: nu.StrArg) -> nu.Nu:
    """``exit`` is one of :data:`~nuspace.shapes.run.EXITS`.

    Raises:
        Refused: Any other exit.
    """
    known = nu.List.of(*EXITS).contains(exit)
    return nu.RaiseIf(
        known.not_(), "exit ", exit, " is none of ", ", ".join(EXITS), exc_cls=Refused
    )


def when(value: nu.StrArg, write: nu.Nu) -> nu.Nu:
    """``write`` when ``value`` is not ``""``."""
    return nu.IfDo(nu.Str(value) != "", write)


def kind_of(id: nu.StrArg) -> nu.Str:
    """The word a message names a node by: its kind, ``cell`` for an id with no node."""
    return nu.Str(Space.nodes[id].kind.fallback(CELL))


def node_known(id: nu.StrArg, what: str = CELL) -> nu.Nu:
    """``id`` is a node. One point read.

    Raises:
        Missing: No node with that id (``no <what> <id>``).
    """
    return nu.RaiseIf(Space.nodes.contains(id).not_(), "no ", what, " ", id, exc_cls=Missing)


def node_live(id: nu.StrArg, what: str = CELL) -> nu.Nu:
    """``id`` is a node in the space: reachable from root through live entries.

    Reads its entries and the planes above them: O(links * depth).

    Raises:
        Missing: No node with that id.
        Removed: Every way down to it passes a removal stamp.
    """
    from .tree import alive  # tree reads this module

    return node_known(id, what) >> nu.RaiseIf(
        alive(id).not_(), kind_of(id), " ", id, " is removed", exc_cls=Removed
    )


def a_plane(id: nu.StrArg) -> nu.Nu:
    """``id`` is a plane in the space: a node, a container, live.

    Raises:
        Missing: No node with that id.
        Removed: It is removed.
        Refused: It is a cell, which holds nothing.
    """
    return node_live(id, PLANE) >> nu.RaiseIf(
        Space.nodes[id].kind != PLANE, "cell ", id, " is not a plane", exc_cls=Refused
    )


def name_spelled(name: nu.StrArg) -> nu.Nu:
    """``name`` is slug-safe: letters, digits, ``_``, ``-`` and ``.`` only, and not ``.`` or ``..``.

    A leading ``.`` is an ordinary name (hidden in the sidebar only). No
    spaces, ``/`` or ``@``: a name is a path segment.

    Raises:
        Refused: The name is spelled otherwise.
    """
    rule = "names are letters, digits, _, - and . only, and not . or .."
    n = nu.Str(name)
    bad = (n == ".").or_(n == "..").or_(nu.Bool(InNameChars(n)).not_())
    return nu.RaiseIf(bad, "name ", n, ": ", rule, exc_cls=Refused)


def name_free(container: nu.StrArg, name: nu.StrArg, owner: nu.StrArg | Unset = UNSET) -> nu.Nu:
    """No live entry of ``container`` other than ``owner``'s holds ``name``. One point read.

    Raises:
        Exists: The name is taken in that plane.
    """
    held = Space.indexes.by_name[container].ids.get_item(name, "")
    taken = held != "" if owner is UNSET else (held != "").and_(held != owner)
    return nu.RaiseIf(taken, "name ", name, " is taken in plane ", container, exc_cls=Exists)


def anchored(container: nu.StrArg, anchor: nu.StrArg | Unset, id: nu.StrArg) -> nu.Nu:
    """``anchor``, when one is given, is a live entry of ``container``, and not ``id`` itself.

    Args:
        container: The plane ``id`` goes into.
        anchor: The ``before`` or ``after`` id, UNSET for the end.
        id: The id being placed.

    Raises:
        Missing: No node with the anchor's id.
        Removed: The anchor's entry there is stamped.
        Refused: The anchor is the id itself, or is not in that plane.
    """
    if anchor is UNSET:
        return nu.Noop()
    listed = Space.entries[container].children
    return (
        node_known(anchor)
        >> nu.RaiseIf(
            nu.Str(anchor) == id,
            kind_of(id),
            " ",
            id,
            " cannot be placed next to itself",
            exc_cls=Refused,
        )
        >> nu.RaiseIf(
            listed.contains(anchor).not_(),
            kind_of(anchor),
            " ",
            anchor,
            " is not on plane ",
            container,
            exc_cls=Refused,
        )
        >> nu.RaiseIf(
            listed[anchor].removed_at.exists(),
            kind_of(anchor),
            " ",
            anchor,
            " is removed",
            exc_cls=Removed,
        )
    )


def not_root(id: nu.StrArg, doing: str) -> nu.Nu:
    """Refuse an op on root.

    Raises:
        Refused: ``id`` is root.
    """
    return nu.RaiseIf(nu.Str(id) == ROOT, "root cannot be ", doing, exc_cls=Refused)
