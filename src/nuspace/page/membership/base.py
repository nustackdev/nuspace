"""``Membership``: what ``Add`` and ``Remove`` have in common."""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from nuspace.page.category import Category


if TYPE_CHECKING:
    import nu
    from nuspace.page.refs import PageRunRef


__all__ = ["Membership"]


class Membership(Category):
    """What a person may do with which Blocks there are. The arrangement does it, so the line needs one."""

    category: ClassVar[str] = "membership"

    #: Whether a person may add Blocks from the start. :class:`~.add.Add` turns it on.
    add_enabled: ClassVar[bool] = False
    #: Whether a person may remove Blocks from the start. :class:`~.remove.Remove` turns it on.
    remove_enabled: ClassVar[bool] = False

    @classmethod
    def enable(cls, ref: PageRunRef) -> nu.Nu:
        """Says both."""
        return ref.membership.enable(cls.add_enabled, cls.remove_enabled)
