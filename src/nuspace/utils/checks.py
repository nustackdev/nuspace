"""What the ops share: the checks they make before they write, and one guarded write.

An op reads what decides it inside its term, so under ``nuspace.atomic`` a
check and the write it guards land in one commit. Each check is one or two
point reads and raises, never writes. The error says why
(:mod:`nuspace.errors`) and names the id or key, so a caller, a person or
an agent, sees what was refused.

Literal arguments are checked at build: a key spelled wrong raises before
anything runs.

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
from nuspace.errors import Ended, Exists, Missing, Refused, Removed
from nuspace.shapes.exec import EXITS
from nuspace.shapes.node import CELL, PLANE, ROOT
from nuspace.shapes.space import Space

from .interactions import InKeyChars, in_key_chars


if TYPE_CHECKING:
    import nustd.kv


__all__ = [
    "a_plane",
    "anchored",
    "exit_known",
    "id_spelled",
    "kind_of",
    "live",
    "name_free",
    "name_spelled",
    "node_known",
    "node_live",
    "not_ended",
    "not_root",
    "refuse",
    "row_known",
    "text",
    "when",
]


def text(*parts: object) -> object:
    """A message from parts, any of them a term: a plain str when every part is one."""
    if all(isinstance(p, str) for p in parts):
        return "".join(parts)  # type: ignore[arg-type]
    out = nu.Str(parts[0])
    for part in parts[1:]:
        out = out + nu.Str(part)
    return out


def refuse(cond: object, exc: type[BaseException], *msg: object) -> nu.Nu:
    """Raise ``exc`` with ``msg`` when ``cond`` reads true. NULL reads false."""
    return nu.IfDo(cond, nu.Raise(text(*msg), exc_cls=exc))


def row_known(rows: nustd.kv.DictRef, id: nu.StrArg, what: str) -> nu.Nu:
    """``id`` has a row in ``rows``.

    Raises:
        Missing: No row with that id.
    """
    return refuse(rows.contains(id).not_(), Missing, "no ", what, " ", id)


def live(rows: nustd.kv.DictRef, id: nu.StrArg, what: str) -> nu.Nu:
    """``id`` has a row in ``rows`` and it is not removed. Two point reads.

    Raises:
        Missing: No row with that id.
        Removed: The row is removed.
    """
    return row_known(rows, id, what) >> refuse(
        rows[id].removed_at.exists(), Removed, what, " ", id, " is removed"
    )


def id_spelled(id: nu.StrArg, what: str) -> nu.Nu:
    """A caller given ``id`` is key chars, as keys are: ids are slugs.

    An id lands in urls and paths (``/c/~<id>``), so it holds only what
    reads the same everywhere. Minted ids (``p_<hex>_<hex>_<hex>``) and
    root's pass. A literal id is checked at build, a term
    when it evaluates.

    Raises:
        Refused: The id is empty or not key chars.
    """
    spelled = f"{what} ids are key chars: letters, digits, _ and -"
    if isinstance(id, str):
        if not in_key_chars(id):
            raise Refused(f"{what} id {id!r}: {spelled}")
        return nu.Noop()
    return refuse(nu.Bool(InKeyChars(id)).not_(), Refused, what, " id ", id, ": ", spelled)


def not_ended(rows: nustd.kv.DictRef, id: nu.StrArg, what: str) -> nu.Nu:
    """``id`` has a row in ``rows`` and it has not ended.

    Raises:
        Missing: No row with that id.
        Ended: It already ended.
    """
    return row_known(rows, id, what) >> refuse(
        rows[id].ended_at.exists(), Ended, what, " ", id, " already ended"
    )


def exit_known(exit: nu.StrArg) -> nu.Nu:
    """``exit`` is one of :data:`~nuspace.shapes.exec.EXITS`. A literal is checked at build.

    Raises:
        Refused: Any other exit.
    """
    if isinstance(exit, str):
        if exit not in EXITS:
            raise Refused(f"exit {exit!r} is none of {EXITS}")
        return nu.Noop()
    return refuse(nu.List.of(*EXITS).contains(exit).not_(), Refused, "exit ", exit, " is unknown")


def when(value: nu.StrArg, write: nu.Nu) -> nu.Nu:
    """``write`` when ``value`` is not ``""``. A literal decides at build."""
    if isinstance(value, str):
        return write if value else nu.Noop()
    return nu.IfDo(nu.Str(value) != "", write)


def kind_of(id: nu.StrArg) -> nu.Str:
    """The word a message names a node by: its kind, ``cell`` for an id with no node."""
    return nu.Str(Space.nodes[id].kind.fallback(CELL))


def node_known(id: nu.StrArg, what: str = CELL) -> nu.Nu:
    """``id`` is a node. One point read.

    Raises:
        Missing: No node with that id (``no <what> <id>``).
    """
    return refuse(Space.nodes.contains(id).not_(), Missing, "no ", what, " ", id)


def node_live(id: nu.StrArg, what: str = CELL) -> nu.Nu:
    """``id`` is a node in the space: reachable from root through live entries.

    Reads its entries and the planes above them: O(links * depth).

    Raises:
        Missing: No node with that id.
        Removed: Every way down to it passes a removal stamp.
    """
    from .tree import alive  # tree reads this module

    return node_known(id, what) >> refuse(
        alive(id).not_(), Removed, kind_of(id), " ", id, " is removed"
    )


def a_plane(id: nu.StrArg) -> nu.Nu:
    """``id`` is a plane in the space: a node, a container, live.

    Raises:
        Missing: No node with that id.
        Removed: It is removed.
        Refused: It is a cell, which holds nothing.
    """
    return node_live(id, PLANE) >> refuse(
        Space.nodes[id].kind != PLANE, Refused, "cell ", id, " is not a plane"
    )


def name_spelled(name: nu.StrArg) -> nu.Nu:
    """``name`` is a name a cell can take: not empty, no ``/``, no ``~`` first, not ``.`` or ``..``.

    A leading ``.`` is an ordinary name (hidden in the sidebar only). A
    literal is checked at build, a term when it evaluates.

    Raises:
        Refused: The name is spelled otherwise.
    """
    rule = "names are not empty, hold no /, never start with ~ and are not . or .."
    if isinstance(name, str):
        if name in ("", ".", "..") or "/" in name or name.startswith("~"):
            raise Refused(f"name {name!r}: {rule}")
        return nu.Noop()
    n = nu.Str(name)
    bad = (n == "").or_(n == ".").or_(n == "..").or_(n.contains("/")).or_(n.startswith("~"))
    return refuse(bad, Refused, "name ", n, ": ", rule)


def name_free(container: nu.StrArg, name: nu.StrArg, owner: nu.StrArg | None = None) -> nu.Nu:
    """No live entry of ``container`` other than ``owner``'s holds ``name``. One point read.

    Raises:
        Exists: The name is taken in that plane.
    """
    held = Space.indexes.by_name[container].ids.get_item(name, "")
    taken = held != "" if owner is None else (held != "").and_(held != owner)
    return refuse(taken, Exists, "name ", name, " is taken in plane ", container)


def anchored(container: nu.StrArg, anchor: nu.StrArg | None, id: nu.StrArg) -> nu.Nu:
    """``anchor``, when one is given, is a live entry of ``container``, and not ``id`` itself.

    Args:
        container: The plane ``id`` goes into.
        anchor: The ``before`` or ``after`` id, None for the end.
        id: The id being placed.

    Raises:
        Missing: No node with the anchor's id.
        Removed: The anchor's entry there is stamped.
        Refused: The anchor is the id itself, or is not in that plane.
    """
    if anchor is None:
        return nu.Noop()
    if isinstance(anchor, str) and isinstance(id, str) and anchor == id:
        msg = f"cell {id} cannot be placed next to itself"
        raise Refused(msg)
    listed = Space.entries[container].children
    return (
        node_known(anchor)
        >> refuse(
            nu.Str(anchor) == id, Refused, kind_of(id), " ", id, " cannot be placed next to itself"
        )
        >> refuse(
            listed.contains(anchor).not_(),
            Refused,
            kind_of(anchor),
            " ",
            anchor,
            " is not on plane ",
            container,
        )
        >> refuse(
            listed[anchor].removed_at.exists(), Removed, kind_of(anchor), " ", anchor, " is removed"
        )
    )


def not_root(id: nu.StrArg, doing: str) -> nu.Nu:
    """Refuse an op on root. A literal at build.

    Raises:
        Refused: ``id`` is root.
    """
    msg = f"root cannot be {doing}"
    if isinstance(id, str):
        if id == ROOT:
            raise Refused(msg)
        return nu.Noop()
    return refuse(nu.Str(id) == ROOT, Refused, msg)
