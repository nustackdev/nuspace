"""The tab's toaster: failures, and what a create made.

A failed interaction shows here (:meth:`~nuspace.web.drivers._arms.Arms.event`),
and what a create the tab sent made is written here as ``created {token,
id, name}`` (:meth:`~nuspace.web.drivers._arms.Arms.created`). It lives as
long as the tab. The Undo on a delete toast is SpaceRef's ``restore``
(:mod:`.space`), like any other core op.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from nuspace.web.refs._base import MountedRef, toast


if TYPE_CHECKING:
    from nu.lang import Nu, StrArg


__all__ = ["ToastRef"]


class ToastRef(MountedRef):
    """Where a tab shows toasts: the ui-kit's toaster, one per tab.

    Written only: it hears nothing.
    """

    _wire_type: ClassVar[str] = "ToastRef"

    def show(self, kind: StrArg, message: StrArg) -> Nu:
        """Show a toast: ``kind`` as its title, ``message`` under it."""
        return toast(self, kind, message)
