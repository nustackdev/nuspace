"""``Executor``: how the Blocks of a Page run."""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from nuspace.page.blocks import all_blocks


if TYPE_CHECKING:
    import nu
    from nuspace.page.base import Page


__all__ = ["Executor"]


class Executor:
    """How the Blocks of a Page run, also when no window shows it.

    ::

        import nu
        from nucell_std.orchestration import run_all
        from nuspace.page import Page, arrangement, blocks, executors, logged

        class Once(executors.Executor):
            def term(self, page):
                # One that fails says so in its place, and is no reason to end the Page.
                return logged(run_all(cells=blocks().to_list())) >> nu.Park()

        class Report(Page, arrangement.Layout):
            executor = Once()
    """

    #: What it needs in the class line of the Page.
    requires: ClassVar[tuple[type, ...]] = ()
    #: Whether it runs only what is loaded of a lazy ``List``, so that this is worked out also without a window.
    windowed: ClassVar[bool] = False

    def cells(self, page: type[Page]) -> tuple[nu.List, nu.Nu]:
        """The ids of the Blocks it runs, and what tells that they are others. Each has its place in the window."""
        return all_blocks()

    def term(self, page: type[Page]) -> nu.Nu:
        """What runs the Blocks. It goes on beside all else the Page does, and what fails here ends the Page.

        Args:
            page: The kind of the Page, for what its class line says.
        """
        raise NotImplementedError
