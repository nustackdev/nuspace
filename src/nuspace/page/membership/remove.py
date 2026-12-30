"""``Remove``: a person removes Blocks, and takes that back, or takes one to another Page."""

from __future__ import annotations

from typing import ClassVar

from .base import Membership


__all__ = ["Remove"]


class Remove(Membership):
    """Blocks are taken out of the space, with all they keep, so they can come back where they were."""

    #: Whether that is on from the start. ``ref.membership.set_remove(...)`` changes it.
    remove_enabled: ClassVar[bool] = True
