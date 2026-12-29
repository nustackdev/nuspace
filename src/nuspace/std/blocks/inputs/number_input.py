"""A number, typed."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nustd.ui as ui
from nu.lang import UNSET, Unset
from nucell.recipe import Recipe
from nucell.spec import Spec
from nucell_std.state import state

from ._editor import CONTROL, Number, bounds, editor, keep_bounds, made_input


if TYPE_CHECKING:
    import nu


__all__ = ["NUMBER_INPUT", "NUMBER_INPUT_RECIPE"]


def number_input() -> nu.Nu:
    """The number, kept live both ways. Cleared, there is none."""
    control = CONTROL.to(ui.NumberInputRef.slot())
    return editor(
        control,
        lambda cell: state(Number, cell).number,
        lambda number: number.fallback(""),
        bounds(control),
    )


def _number_input(
    value: nu.FloatArg | Unset = UNSET,
    label: nu.StrArg = "number_input",
    min: nu.FloatArg = 0,
    max: nu.FloatArg = 100,
    step: nu.FloatArg = 1,
    target: nu.StrArg | Unset = UNSET,
) -> nu.Nu:
    number = min if value is UNSET else value
    return made_input(
        label,
        spec="nuspace.number_input",
        version=NUMBER_INPUT.version,
        keep=lambda id: state(Number, id).number.set(number) >> keep_bounds(id, min, max, step),
        target=target,
    )


NUMBER_INPUT = Spec("number_input", "0.1.0", number_input)

NUMBER_INPUT_RECIPE = Recipe(
    "number_input",
    "A number, with its bounds and step under Config.",
    _number_input,
    {"title": "Number input", "icon": "lucide:hash", "menu": "block"},
)
