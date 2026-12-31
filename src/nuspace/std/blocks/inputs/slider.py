"""A number, dragged."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nustd.ui as ui
from nu.lang import UNSET, Unset
from nucell.recipe import Recipe
from nucell.spec import Spec
from nucell_std.state import state
from nuspace.std.blocks.editor import CONTROL, made_editor

from ._input import Number, bounds, input_editor, keep_bounds


if TYPE_CHECKING:
    import nu


__all__ = ["SLIDER", "SLIDER_RECIPE"]


def slider() -> nu.Nu:
    """The slider, kept live both ways."""
    control = CONTROL.to(ui.SliderRef.slot())
    return input_editor(
        control,
        lambda cell: state(Number, cell).number,
        lambda number: number.fallback(0),
        bounds(control),
    )


def _slider(
    value: nu.FloatArg | Unset = UNSET,
    label: nu.StrArg = "",
    min: nu.FloatArg = 0,
    max: nu.FloatArg = 100,
    step: nu.FloatArg = 1,
    target: nu.StrArg | Unset = UNSET,
) -> nu.Nu:
    number = min if value is UNSET else value
    return made_editor(
        SLIDER,
        label,
        keep=lambda id: state(Number, id).number.set(number) >> keep_bounds(id, min, max, step),
        target=target,
    )


SLIDER = Spec("slider", "0.1.0", slider)

SLIDER_RECIPE = Recipe(
    "slider",
    "A number on a slider, its range under Config.",
    _slider,
    {"title": "Slider", "icon": "lucide:gauge", "group": "inputs", "is_block": True},
)
