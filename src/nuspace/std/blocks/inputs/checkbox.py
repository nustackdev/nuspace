"""An on or off, as a checkbox."""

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


__all__ = ["CHECKBOX", "CHECKBOX_RECIPE"]


def checkbox() -> nu.Nu:
    """The checkbox, kept live both ways."""
    return input_editor(
        CONTROL.to(ui.CheckboxRef.slot()),
        lambda cell: state(Flag, cell).flag,
        lambda flag: flag.fallback(False),
    )


def _checkbox(
    value: nu.BoolArg = False,
    label: nu.StrArg = "",
    target: nu.StrArg | Unset = UNSET,
) -> nu.Nu:
    return made_editor(
        CHECKBOX,
        label,
        keep=lambda id: state(Flag, id).flag.set(value),
        target=target,
    )


CHECKBOX = Spec("checkbox", "0.1.0", checkbox)

CHECKBOX_RECIPE = Recipe(
    "checkbox",
    "An on or off, the block's own or any other's.",
    _checkbox,
    {"title": "Checkbox", "icon": "lucide:square-check-big", "group": "inputs", "is_block": True},
)
