"""``lazy_list``: only the Blocks run that are loaded."""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from nuspace.page.arrangement import List
from nuspace.page.arrangement.window import loaded

from .supervise import Supervise


if TYPE_CHECKING:
    import nu
    from nuspace.page.base import Page


__all__ = ["LazyList", "lazy_list"]


class LazyList(Supervise):
    """The Blocks that are loaded of a lazy ``List``. See :func:`lazy_list`."""

    requires: ClassVar[tuple[type, ...]] = (List,)
    windowed: ClassVar[bool] = True

    def cells(self, page: type[Page]) -> tuple[nu.List, nu.Nu]:
        """Those that are loaded, the one that is nearest to the view first."""
        ids, change = loaded()
        # One that follows its end is read from there.
        return (ids.reversed().to_list() if page.starts_newest() else ids), change


def lazy_list() -> LazyList:
    """For a ``List`` with ``lazy``: a Block runs once it is loaded, and goes on from then.

    Without a window nothing more is loaded, so those run that the Page begins with.

    ::

        from nuspace.page import Page, arrangement, executors, viewport

        class Chat(Page, arrangement.List, viewport.Follow):
            lazy = True
            executor = executors.web.lazy_list()
    """
    return LazyList()
