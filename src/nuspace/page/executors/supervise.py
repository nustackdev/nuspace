"""``supervise``: all Blocks of a Page run, side by side."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nucell_std import orchestration
from nuspace.page.blocks import blocks, on_blocks_change


if TYPE_CHECKING:
    import nu


__all__ = ["supervise"]


def supervise() -> nu.Nu:
    """Run each Block for as long as it is on the Page. One that fails stays down until it is asked to run again."""
    return orchestration.supervise(
        cells=blocks().to_list(), change=on_blocks_change(), again="never"
    )
