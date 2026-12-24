r"""Selectors: text that finds cells by what they have.

::

    selector  =  ">"? part ( ( ">" / " " ) part )*

    part      =  ( name / "*" ) test*
              /  test+

    test      =  "#" id
              /  "." class
              /  "[" attribute ( "=" value )? "]"

    value     =  '"' text '"'
              /  anything up to "]"

``draft``, ``#h1`` and ``.web`` are short for ``[name=draft]``, ``[id=h1]`` and
``[class=web]``.

A value needs quotes when it is empty, has a ``]`` in it, or starts or ends
with a space or a quote. Between quotes, ``\"`` is a quote and ``\\`` a
backslash. Whitespace is free around ``>``, inside ``[ ]`` and at both ends.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

from .slug import SLUG


__all__ = ["Has", "Part", "Selector", "parse_selector"]


@dataclass(frozen=True, slots=True)
class Has:
    """``[icon=bot]``: one thing a cell must have.

    Attributes:
        name: ``id``, ``name``, ``class`` or the name of an attribute.
        value: The value it must have, as text. ``None``: any.
    """

    name: str
    value: str | None = None


@dataclass(frozen=True, slots=True)
class Part:
    """What one cell must have: every test. No tests, as in ``*``: any cell.

    ``direct`` is ``>``: directly below the part before it, not just somewhere
    below. The first part is below the cell the selector is used from, so if it
    is direct, nothing matches without that cell.
    """

    tests: tuple[Has, ...]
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


_BLANK = " \t\r\n\f"
_SPACE = re.compile(f"[{_BLANK}]*")
_QUOTED = re.compile(r'"((?:[^"\\]|\\["\\])*)')
_ESCAPE = re.compile(r"\\(.)")

# One function per rule. Each returns what it read at ``pos``, and where that ends.


def _join(text: str, pos: int) -> tuple[bool, int]:
    """What joins two parts: whether it is ``>``."""
    after = _space(text, pos)
    if text[after] == ">":
        return True, _space(text, after + 1)
    if after == pos:
        raise _unexpected(text, pos, f"unexpected {text[pos]!r}")
    return False, after


def _part(text: str, pos: int) -> tuple[tuple[Has, ...], int]:
    start = pos
    tests: list[Has] = []
    if text.startswith("*", pos):
        pos += 1
    elif name := SLUG.match(text, pos):
        tests.append(Has("name", name[0]))
        pos = name.end()
    while text.startswith(("#", ".", "["), pos):
        test, pos = _test(text, pos)
        tests.append(test)
    if pos == start:
        raise _unexpected(text, pos, "expected a name, '*', '#', '.' or '['")
    return tuple(tests), pos


def _test(text: str, pos: int) -> tuple[Has, int]:
    if text[pos] == "#":
        id, pos = _slug(text, pos + 1, "an id")
        return Has("id", id), pos
    if text[pos] == ".":
        cls, pos = _slug(text, pos + 1, "a class")
        return Has("class", cls), pos
    name, pos = _slug(text, _space(text, pos + 1), "an attribute")
    pos = _space(text, pos)
    value = None
    if text.startswith("=", pos):
        read = _quoted if text.startswith('"', start := _space(text, pos + 1)) else _bare
        value, pos = read(text, start)
    if not text.startswith("]", pos):
        raise _unexpected(text, pos, "expected ']'")
    return Has(name, value), pos + 1


def _quoted(text: str, pos: int) -> tuple[str, int]:
    quoted = _QUOTED.match(text, pos)
    end = quoted.end()
    if text.startswith("\\", end):
        raise _refused(text, end, r"only \" and \\ are escapes")
    if end == len(text):
        raise _refused(text, pos, "the quote is never closed")
    return _ESCAPE.sub(r"\1", quoted[1]), _space(text, end + 1)


def _bare(text: str, pos: int) -> tuple[str, int]:
    end = text.find("]", pos)
    if end == -1:
        raise _refused(text, len(text), "expected ']'")
    value = text[pos:end].rstrip(_BLANK)
    if not value:
        raise _refused(text, pos, 'expected a value, write "" for an empty one')
    if value.endswith('"'):
        raise _refused(text, pos, "a value that ends with a quote goes between quotes")
    return value, end


def _slug(text: str, pos: int, what: str) -> tuple[str, int]:
    slug = SLUG.match(text, pos)
    if slug is None:
        raise _unexpected(text, pos, f"expected {what}")
    return slug[0], slug.end()


def _space(text: str, pos: int) -> int:
    """Where the whitespace at ``pos`` ends."""
    return _SPACE.match(text, pos).end()


def _unexpected(text: str, pos: int, why: str) -> ValueError:
    """Something else is at ``pos`` than the grammar allows. A ``:`` there is one kept for later."""
    if text.startswith(":", pos):
        why = "':' is reserved for tests other layers add"
    return _refused(text, pos, why)


def _refused(text: str, pos: int, why: str) -> ValueError:
    return ValueError(f"selector {text!r}, position {pos}: {why}")
