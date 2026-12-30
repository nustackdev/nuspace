"""``supervise``: all Blocks of a Page run, side by side."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nucell_std import orchestration

from .base import Executor


if TYPE_CHECKING:
    import nu
    from nuspace.page.base import Page


__all__ = ["Supervise", "supervise"]


class Supervise(Executor):
    """All Blocks, whether or not one looks at them.

    Each runs for as long as it is on the Page. One that fails stays down until it is asked to run
    again.
    """

    def term(self, page: type[Page]) -> nu.Nu:
        """Those that :meth:`cells` says, begun in that order."""
        ids, change = self.cells(page)
        return orchestration.supervise(cells=ids, change=change, again="never")


def supervise() -> Supervise:
    """All Blocks of the Page run. What each kind of Page has that says no other.

    Where one runs is not said here but by its class, as anywhere in a space: ``mp-proc`` on a
    Block gives it a process of its own, and ``mp-children`` on the Page gives one to each.
    """
    return Supervise()
