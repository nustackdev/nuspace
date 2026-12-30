"""``Add``: a person adds Blocks."""

from __future__ import annotations

from typing import ClassVar

from .base import Membership


__all__ = ["Add"]


class Add(Membership):
    """New Blocks, each from a Recipe, where they are asked for. With the arrangement off only at the end."""

    #: Whether that is on from the start. ``ref.membership.set_add(...)`` changes it.
    add_enabled: ClassVar[bool] = True
