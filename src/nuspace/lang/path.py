"""Paths: text that leads to one cell by names, step by step.

::

    path  =  "/" ( step ( "/" step )* )?
          /  step ( "/" step )*

    step  =  ".." or "." or a name
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from nuspace.lang.slug import SLUG, is_slug


__all__ = ["UP", "Path", "parse_path"]


#: The step to the parent. Never a name: a slug has no dots.
UP = ".."


@dataclass(frozen=True, slots=True)
class Path:
    """A parsed path: where it starts, and the steps to take in order.

    Attributes:
        absolute: Starts at the root. Otherwise it starts at a given cell.
        steps: Each the name of a child, or :data:`UP`. None: the start itself.
    """

    absolute: bool
    steps: tuple[str, ...]


@lru_cache(maxsize=1024)
def parse_path(text: str) -> Path:
    """The path written in ``text``.

    A ``.`` step goes nowhere, so it is left out. Every other step is kept:
    ``foo/..`` is two steps.

    Raises:
        ValueError: The text is not a path.
    """
    absolute = text.startswith("/")
    if text == "/":
        return Path(absolute, ())
    steps = []
    pos = 1 if absolute else 0
    while pos <= len(text):
        step, end = _step(text, pos)
        if step != ".":
            steps.append(step)
        pos = end + 1
    return Path(absolute, tuple(steps))


def _step(text: str, pos: int) -> tuple[str, int]:
    """The step at ``pos``, and where it ends: at a ``/`` or at the end of the text."""
    end = text.find("/", pos)
    if end == -1:
        end = len(text)
    step = text[pos:end]
    if step in (".", UP) or is_slug(step):
        return step, end
    if not step:
        raise _refused(text, pos, "a step is missing")
    name = SLUG.match(text, pos)
    bad = name.end() if name else pos
    raise _refused(text, bad, f"{text[bad]!r} can't be in a name")


def _refused(text: str, pos: int, why: str) -> ValueError:
    return ValueError(f"path {text!r}, position {pos}: {why}")
