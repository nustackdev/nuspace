"""What the body of a Recipe says of itself, for a person who picks one: its docstring and its arguments."""

from __future__ import annotations

import functools
import inspect
import re
from reprlib import Repr
from typing import TYPE_CHECKING

from nu.lang import UNSET


if TYPE_CHECKING:
    from collections.abc import Callable


__all__ = ["args", "docs"]


#: How long the text of a type or a default gets.
_LONGEST = 80

#: Looks only at the start of what is long, and takes a repr that fails.
_REPR = Repr()
_REPR.maxstring = _REPR.maxother = _LONGEST


def docs(body: Callable[..., object]) -> str:
    """Its docstring without the indents, or ``""``."""
    try:
        # A partial has the docstring of all partials.
        return inspect.getdoc(body.func if isinstance(body, functools.partial) else body) or ""
    except Exception:
        return ""


def args(body: Callable[..., object]) -> list[dict[str, object]]:
    """Its arguments, ``{name, type, default, required}`` each, both texts as Python writes them.

    ``default`` is ``None`` when it only says that nothing was given, or has no such text. It is
    empty for a body that can't be inspected.
    """
    try:
        params = inspect.signature(body).parameters.values()
        return [
            {
                "name": param.name,
                "type": _type(param),
                "default": _default(param),
                "required": param.default is param.empty,
            }
            for param in params
            if param.kind not in (param.VAR_POSITIONAL, param.VAR_KEYWORD)
        ]
    except Exception:
        return []


def _type(param: inspect.Parameter) -> str:
    """``nu.StrArg | Unset`` is ``str``: whoever picks one gives a plain value or nothing."""
    if param.annotation is param.empty:
        return ""
    said = param.annotation
    said = said if isinstance(said, str) else inspect.formatannotation(said)
    # An alias such as ``nu.StrArg`` that was evaluated has all it stands for.
    said = said.partition(" | Nu[")[0]
    said = " | ".join(part for part in said.split(" | ") if part != "Unset")
    said = re.sub(r"\bnu\.", "", said)
    return _cut(re.sub(r"\b(\w+)Arg\b", _plain, said))


def _plain(alias: re.Match[str]) -> str:
    return "None" if alias[1] == "None" else alias[1].lower()


def _default(param: inspect.Parameter) -> str | None:
    if param.default is param.empty or param.default is UNSET:
        return None
    said = _REPR.repr(param.default)
    # As of an object with no repr of its own, or with one that fails.
    return None if said.startswith("<") else _cut(said)


def _cut(said: str) -> str:
    return said if len(said) <= _LONGEST else said[: _LONGEST - 1] + "…"
