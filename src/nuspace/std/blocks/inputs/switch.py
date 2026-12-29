"""An on or off, as a switch."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nustd.ui as ui
from nu.lang import UNSET, Unset
from nucell.recipe import Recipe
from nucell.spec import Spec
from nucell_std.state import state

from ._editor import CONTROL, Flag, editor, made_input


if TYPE_CHECKING:
    import nu


__all__ = ["SWITCH", "SWITCH_RECIPE"]


def switch() -> nu.Nu:
    """The switch, kept live both ways."""
    return editor(
        CONTROL.to(ui.SwitchRef.slot()),
        lambda cell: state(Flag, cell).flag,
        lambda flag: flag.fallback(False),
    )


def _switch(
    value: nu.BoolArg = False,
    label: nu.StrArg = "switch",
    target: nu.StrArg | Unset = UNSET,
) -> nu.Nu:
    return made_input(
        label,
        spec="nuspace.switch",
        version=SWITCH.version,
        keep=lambda id: state(Flag, id).flag.set(value),
        target=target,
    )


SWITCH = Spec("switch", "0.1.0", switch)

SWITCH_RECIPE = Recipe(
    "switch",
    "An on or off, the block's own or any other's.",
    _switch,
    {"title": "Switch", "icon": "lucide:toggle-right", "menu": "block"},
)
