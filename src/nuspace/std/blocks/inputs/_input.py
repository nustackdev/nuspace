"""What all inputs share: a control over one value, kept live both ways."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv as kv
import nustd.ui as ui
from nucell_std.state import state
from nuspace.std.blocks.editor import Setting, both_ways, editor


if TYPE_CHECKING:
    from collections.abc import Callable, Sequence


__all__ = ["Bounds", "Flag", "Number", "bounds", "input_editor", "keep_bounds"]


class Number(nu.Shape):
    """What a number input and a slider edit."""

    number = kv.FloatRef.slot()


class Flag(nu.Shape):
    """What a switch and a checkbox edit."""

    flag = kv.BoolRef.slot()


def input_editor(
    control: ui.Ref,
    value: Callable[[nu.StrArg], kv.Ref],
    shown: Callable[[kv.Ref], nu.Nu],
    settings: Sequence[Setting] = (),
) -> nu.Nu:
    """The program of an input.

    Args:
        control: The control, a ref at :data:`~nuspace.std.blocks.editor.CONTROL`.
        value: From the id of a cell to what is edited of it.
        shown: From that to what the control is set to, also when nothing is kept.
        settings: What else there is in the Config.
    """

    def edit(cell: nu.Ref) -> nu.Nu:
        kept = value(cell)
        return both_ways(kept, control, control.set(kv.atomic(shown(kept))))

    return control.init() >> editor(edit, settings)


class Bounds(nu.Shape):
    """What a number input and a slider keep of their own."""

    min = kv.FloatRef.slot()
    max = kv.FloatRef.slot()
    step = kv.FloatRef.slot()


def bounds(control: ui.NumberInputRef | ui.SliderRef) -> list[Setting]:
    """The bounds and the step of ``control``."""
    kept, number = state(Bounds), ui.NumberInputRef.slot
    return [
        Setting("Min", number(size="sm"), kept.min, 0, control.set_min),
        Setting("Max", number(size="sm"), kept.max, 100, control.set_max),
        Setting("Step", number(min=0, step=0.1, size="sm"), kept.step, 1, control.set_step),
    ]


def keep_bounds(cell: nu.StrArg, min: nu.FloatArg, max: nu.FloatArg, step: nu.FloatArg) -> nu.Nu:
    """Write the :class:`Bounds` of ``cell``."""
    kept = state(Bounds, cell)
    return kept.min.set(min) >> kept.max.set(max) >> kept.step.set(step)
