"""``is_page``: whether a Cell opens as a Page, or as itself. Nothing else decides it."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu


if TYPE_CHECKING:
    from nucell.cell import Cell


__all__ = ["is_page"]


def is_page(cell: Cell) -> nu.Bool:
    """Whether ``cell`` has the class ``page``.

    One without a Spec is none: no Run of it ever begins, so nothing would show,
    not even why. It is one as soon as it gets a Spec.
    """
    return nu.And(cell.cls.fallback([]).contains("page"), cell.spec.is_null().not_())
