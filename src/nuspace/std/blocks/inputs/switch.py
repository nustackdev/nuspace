"""An on or off, as a switch."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nustd.ui as ui
from nu.lang import UNSET, Unset
from nucell.recipe import Recipe
from nucell.spec import Spec
from nucell_std.state import state
from nuspace.std.blocks.editor import CONTROL, made_editor

from ._input import Flag, input_editor


if TYPE_CHECKING:
    import nu


__all__ = ["SWITCH", "SWITCH_RECIPE"]


def switch() -> nu.Nu:
    """The switch, kept live both ways."""
    return input_editor(
        CONTROL.to(ui.SwitchRef.slot()),
        lambda cell: state(Flag, cell).flag,
        lambda flag: flag.fallback(False),
    )


def _switch(
    value: nu.BoolArg = False,
    label: nu.StrArg = "",
    target: nu.StrArg | Unset = UNSET,
) -> nu.Nu:
    return made_editor(
        SWITCH,
        label,
        keep=lambda id: state(Flag, id).flag.set(value),
        target=target,
    )


SWITCH = Spec("switch", "0.1.0", switch)

SWITCH_RECIPE = Recipe(
    "switch",
    "An on or off, the block's own or any other's.",
    _switch,
    {"title": "Switch", "icon": "lucide:toggle-right", "group": "inputs", "is_block": True},
)
