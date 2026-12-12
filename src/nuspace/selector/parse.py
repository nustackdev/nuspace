r"""Selector syntax: what a key of the selector map names.

Keys are written in selector syntax from day one: ``".web"`` is the class
``web``, never a bare ``"web"``, which names a node in the full grammar.
This version takes one class, ``.<class>``, or ``*``, every node (CSS's
universal selector); any other form raises.

The full grammar comes later (``@id``, a bare name, ``name.class``,
descendant and child, a dot in a name escaped as ``\.init``), so a key that
means something else there is refused here rather than read as a class.
"""

from __future__ import annotations

import re


__all__ = ["EVERY", "class_of"]


#: The universal selector: every node, whatever its classes.
EVERY = "*"


#: A class name: what ``.<class>`` may hold.
_CLASS = re.compile(r"[A-Za-z0-9_-]+")


def class_of(selector: str) -> str:
    """The class a selector names: ``".web"`` -> ``"web"``; :data:`EVERY` for every node.

    Raises:
        ValueError: Any other form: a bare name, an id, a compound or
            descendant selector. The full grammar comes later.
    """
    if selector == EVERY:
        return EVERY
    if (
        not isinstance(selector, str)
        or not selector.startswith(".")
        or not _CLASS.fullmatch(selector[1:])
    ):
        msg = f"Selector {selector!r}: one class only for now, eg '.web', or '*'"
        raise ValueError(msg)
    return selector[1:]
