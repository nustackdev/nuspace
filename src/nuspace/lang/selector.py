r"""Selectors: text that finds cells by what they have.

::

    selector  =  ">"? part ( ( ">" / " " ) part )*

    part      =  ( name / "*" ) test*
              /  test+

    test      =  "#" id
              /  "." class
              /  "[" attribute ( "=" value )? "]"

    value     =  slug
              /  '"' text '"'

In text, ``\"`` is a quote and ``\\`` a backslash. Whitespace is free around
``>``, inside ``[ ]`` and at both ends. An attribute is never ``id``, ``name``
or ``class``: those are ``#x``, ``x`` and ``.x``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

from nuspace.lang.slug import SLUG, TAKEN


__all__ = ["Attribute", "Class", "Id", "Name", "Part", "Selector", "Test", "parse_selector"]


@dataclass(frozen=True, slots=True)
class Name:
    """``draft``: the cell has this name."""

    name: str


@dataclass(frozen=True, slots=True)
class Id:
    """``#h1``: the cell has this id."""

    id: str


@dataclass(frozen=True, slots=True)
class Class:
    """``.web``: the cell has this class."""

    name: str


@dataclass(frozen=True, slots=True)
class Attribute:
    """``[icon=bot]``: the cell has this attribute with this value. ``None``: with any value."""

    name: str
    value: str | None = None


#: One thing a cell must have.
Test = Name | Id | Class | Attribute


@dataclass(frozen=True, slots=True)
class Part:
    """What one cell must have: every test. No tests, as in ``*``: any cell.

    ``direct`` is ``>``: directly below the part before it, not just somewhere
    below. The first part is below the cell the selector is used from, so if it
    is direct, nothing matches without that cell.
    """

    tests: tuple[Test, ...]
    direct: bool = False


@dataclass(frozen=True, slots=True)
class Selector:
    """A parsed selector: its parts from the top down. The last one is the cell it finds."""

    parts: tuple[Part, ...]


@lru_cache(maxsize=1024)
def parse_selector(text: str) -> Selector:
    """The selector written in ``text``.

    Raises:
        ValueError: The text is not a selector.
    """
    parts = []
    pos = _space(text, 0)
    direct = text.startswith(">", pos)
    if direct:
        pos = _space(text, pos + 1)
    while True:
        tests, pos = _part(text, pos)
        parts.append(Part(tests, direct))
        if _space(text, pos) == len(text):
            return Selector(tuple(parts))
        direct, pos = _join(text, pos)


_SPACE = re.compile(r"[ \t\r\n\f]*")
_QUOTED = re.compile(r'"((?:[^"\\]|\\["\\])*)')
_ESCAPE = re.compile(r"\\(.)")

# One function per rule. Each returns what it read at ``pos``, and where that ends.


def _join(text: str, pos: int) -> tuple[bool, int]:
    """What joins two parts: whether it is ``>``."""
    after = _space(text, pos)
    if text[after] == ">":
        return True, _space(text, after + 1)
    if after == pos:
        raise _refused(text, pos, f"unexpected {text[pos]!r}")
    return False, after


def _part(text: str, pos: int) -> tuple[tuple[Test, ...], int]:
    start = pos
    tests: list[Test] = []
    if text.startswith("*", pos):
        pos += 1
    elif name := SLUG.match(text, pos):
        tests.append(Name(name[0]))
        pos = name.end()
    while text.startswith(("#", ".", "["), pos):
        test, pos = _test(text, pos)
        tests.append(test)
    if pos == start:
        raise _refused(text, pos, "expected a name, '*', '#', '.' or '['")
    return tuple(tests), pos


def _test(text: str, pos: int) -> tuple[Test, int]:
    if text[pos] == "#":
        slug, pos = _slug(text, pos + 1, "an id")
        return Id(slug), pos
    if text[pos] == ".":
        slug, pos = _slug(text, pos + 1, "a class")
        return Class(slug), pos
    start = _space(text, pos + 1)
    name, pos = _slug(text, start, "an attribute")
    if name in TAKEN:
        raise _refused(text, start, f"no attribute is called {name!r}, write {TAKEN[name]}")
    pos = _space(text, pos)
    value = None
    if text.startswith("=", pos):
        value, pos = _value(text, _space(text, pos + 1))
        pos = _space(text, pos)
    if not text.startswith("]", pos):
        raise _refused(text, pos, "expected ']'")
    return Attribute(name, value), pos + 1


def _value(text: str, pos: int) -> tuple[str, int]:
    if not text.startswith('"', pos):
        return _slug(text, pos, "a value")
    quoted = _QUOTED.match(text, pos)
    end = quoted.end()
    if text.startswith("\\", end):
        raise _refused(text, end, r"only \" and \\ are escapes")
    if end == len(text):
        raise _refused(text, pos, "the quote is never closed")
    return _ESCAPE.sub(r"\1", quoted[1]), end + 1


def _slug(text: str, pos: int, what: str) -> tuple[str, int]:
    slug = SLUG.match(text, pos)
    if slug is None:
        raise _refused(text, pos, f"expected {what}")
    return slug[0], slug.end()


def _space(text: str, pos: int) -> int:
    """Where the whitespace at ``pos`` ends."""
    return _SPACE.match(text, pos).end()


def _refused(text: str, pos: int, why: str) -> ValueError:
    if text.startswith(":", pos):
        why = "':' is reserved for tests other layers add"
    return ValueError(f"selector {text!r}, position {pos}: {why}")
