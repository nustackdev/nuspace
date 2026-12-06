"""The parse layer: a cell path's segments as normalized navigation items. Pure host code.

A path is a list of segments, each a string or an entry::

    "/"            the root anchor
    "@p_19a"       an id anchor; a bare "@" takes the next part as the id
    "notes"        a name: the child of that name
    ".."           the parent
    "."            here: dropped
    "team/notes"   several parts at once, split on "/"; a trailing "/" is ignored
    [.., c, n]     an entry anchor: a list of ids, the last the node, the one
                   before it the container it was reached through ("" for none)

An anchor anywhere resets: what came before it is dropped. ``name/..``
cancels lexically, so a normalized path is an anchor, then the ``..`` left
over, then names. No store and no nu: :func:`parse` is a function of its
input.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Iterable


__all__ = ["ById", "Item", "Name", "Root", "Stay", "Through", "Up", "parse", "tokens"]


@dataclass(frozen=True, slots=True)
class Root:
    """The root anchor, ``/``."""


@dataclass(frozen=True, slots=True)
class ById:
    """An id anchor, ``@<id>``: the node with that id, through its canonical parent."""

    id: str


@dataclass(frozen=True, slots=True)
class Through:
    """An entry anchor: ``node`` as reached through ``container``, ``""`` for none."""

    container: str
    node: str


@dataclass(frozen=True, slots=True)
class Name:
    """A step down: the child named ``name``."""

    name: str


@dataclass(frozen=True, slots=True)
class Up:
    """A step up, ``..``: the container."""


@dataclass(frozen=True, slots=True)
class Stay:
    """``.``: no step."""


#: One navigation item.
Item = Root | ById | Through | Name | Up | Stay

#: What a normalized path starts with.
Anchor = Root | ById | Through


def _refused(segments: object, why: str) -> ValueError:
    return ValueError(f"cell path {segments!r}: {why}")


def _entry(segments: object, seg: list | tuple) -> Through:
    """An entry anchor from a list of ids: the last is the node, the one before its container (``""`` for none)."""
    ids = bool(seg) and all(isinstance(i, str) for i in seg) and all(seg[:-2]) and seg[-1] != ""
    if not ids:
        raise _refused(segments, f"an entry is a list of ids, got {seg!r}")
    return Through(seg[-2] if len(seg) > 1 else "", seg[-1])


def tokens(segments: Iterable[object]) -> list[Item]:
    """Every segment as its items, in order, nothing normalized yet.

    Raises:
        ValueError: An empty segment or part (``a//b``), ``@`` with no id, a
            segment neither a string nor a list of ids.
    """
    held = list(segments)
    out: list[Item] = []
    at_id = False
    for seg in held:
        if isinstance(seg, (list, tuple)):
            if at_id:
                raise _refused(held, "@ takes an id")
            out.append(_entry(held, seg))
            continue
        if not isinstance(seg, str):
            raise _refused(held, f"a segment is a string or an entry, got {seg!r}")
        if seg == "":
            raise _refused(held, "an empty segment")
        rest = seg
        if rest.startswith("/"):
            if at_id:
                raise _refused(held, "@ takes an id")
            out.append(Root())
            rest = rest[1:]
        rest = rest.removesuffix("/")
        for part in rest.split("/") if rest else ():
            if at_id:
                if part in ("", ".", "..") or part.startswith("@"):
                    raise _refused(held, "@ takes an id")
                out.append(ById(part))
                at_id = False
            elif part == "":
                raise _refused(held, "an empty segment")
            elif part == "@":
                at_id = True
            elif part.startswith("@"):
                out.append(ById(part[1:]))
            elif part == ".":
                out.append(Stay())
            elif part == "..":
                out.append(Up())
            else:
                out.append(Name(part))
    if at_id:
        raise _refused(held, "@ takes an id")
    return out


def parse(segments: Iterable[object]) -> tuple[Item, ...]:
    """The segments as normalized items: one anchor, then any ``Up``, then any ``Name``.

    An anchor drops what came before it, ``.`` drops, a name followed by
    ``..`` cancels. ``..`` right after ``/`` is refused here: nothing is
    above the root, whatever the store holds.

    Raises:
        ValueError: What :func:`tokens` refuses; no anchor (a relative path
            has no base); ``..`` above ``/``.
    """
    held = list(segments)
    out: list[Item] = []
    for item in tokens(held):
        if isinstance(item, (Root, ById, Through)):
            out = [item]
        elif isinstance(item, Stay):
            continue
        elif isinstance(item, Up) and out and isinstance(out[-1], Name):
            out.pop()
        elif isinstance(item, Up) and len(out) == 1 and isinstance(out[0], Root):
            raise _refused(held, "nothing above /")
        else:
            out.append(item)
    if not out or not isinstance(out[0], (Root, ById, Through)):
        raise _refused(held, "no anchor: start at /, @id or an entry")
    return tuple(out)
