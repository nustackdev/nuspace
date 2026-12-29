"""``Arrangement``: what a Page needs to know of how its Blocks sit."""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    import nu
    from nuspace.page.refs import PageRunRef


__all__ = ["Arrangement"]


class Arrangement:
    """Where the Blocks of a Page sit. A class line has one, built directly on this."""

    @classmethod
    def show(cls, ref: PageRunRef) -> nu.Nu:
        """Keep the browser shown where the Blocks sit."""
        raise NotImplementedError

    @classmethod
    def place(cls, new: nu.ListArg[str] = (), after: nu.StrArg | None = None) -> nu.Nu:
        """Write down where all Blocks sit, with ``new`` ones below ``after``, at the top for ``None``.

        The new ones need not be on the Page yet. A Block that goes keeps the
        place it has here.
        """
        raise NotImplementedError
