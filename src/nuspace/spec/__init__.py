"""Specs: what a program is made from, and where they are found.

- :mod:`.spec`: the ``Spec`` itself.
- :mod:`.find`: from an id to the Spec, in the installed packages.

Nothing here knows of a space. No package is loaded before one of its Specs is
asked for, and no body is called.
"""

from .find import GROUP, find_spec
from .spec import Spec


__all__ = ["GROUP", "Spec", "find_spec"]
