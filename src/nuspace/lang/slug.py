"""Slugs: letters, digits, ``-`` and ``_``. What ids, names, classes and attribute names are made of."""

from __future__ import annotations

import re


__all__ = ["SLUG", "TAKEN", "is_attribute_name", "is_slug", "is_spec_id", "is_spec_name"]


#: One whole slug, ASCII only.
SLUG = re.compile(r"[A-Za-z0-9_-]+")

#: What a cell has besides its attributes. No attribute is called one of these.
TAKEN = ("id", "name", "class")


def is_slug(text: object) -> bool:
    """Whether ``text`` is a string and a slug. The empty string is not."""
    return isinstance(text, str) and SLUG.fullmatch(text) is not None


def is_attribute_name(text: object) -> bool:
    """Whether an attribute can be called ``text``: a slug that is not taken."""
    return is_slug(text) and text not in TAKEN


def is_spec_name(text: object) -> bool:
    """Whether a Spec can be called ``text`` in its package: slugs with dots between them."""
    return isinstance(text, str) and all(map(is_slug, text.split(".")))


def is_spec_id(text: object) -> bool:
    """Whether ``text`` is the id of a Spec: ``<package>.<name>``, where the package is one slug."""
    return is_spec_name(text) and "." in text
