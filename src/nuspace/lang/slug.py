"""Slugs: letters, digits, ``-`` and ``_``. What ids, names, classes and attribute names are made of."""

from __future__ import annotations

import re


__all__ = ["SLUG", "TAKEN", "is_attribute_name", "is_slug"]


#: One whole slug, ASCII only.
SLUG = re.compile(r"[A-Za-z0-9_-]+")

#: No attribute is called like a cell's own properties. Each with how a selector writes it.
TAKEN = {"id": "#x", "name": "x", "class": ".x"}


def is_slug(text: object) -> bool:
    """Whether ``text`` is a string and a slug. The empty string is not."""
    return isinstance(text, str) and SLUG.fullmatch(text) is not None


def is_attribute_name(text: object) -> bool:
    """Whether an attribute can be called ``text``: a slug that is not taken."""
    return is_slug(text) and text not in TAKEN
