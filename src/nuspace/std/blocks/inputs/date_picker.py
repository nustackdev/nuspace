"""A day."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.ui as ui
from nu.lang import UNSET, Unset
from nucell.recipe import Recipe
from nucell.spec import Spec
from nucell_std.state import state
from nustd.datetime.kv import DateRef

from ._editor import CONTROL, editor, made_input


if TYPE_CHECKING:
    from nustd.datetime import DateArg


__all__ = ["DATE_PICKER", "DATE_PICKER_RECIPE", "Date"]


class Date(nu.Shape):
    """What a date picker edits."""

    date = DateRef.slot()


def date_picker() -> nu.Nu:
    """The day, kept live both ways. Cleared, there is none."""
    return editor(
        CONTROL.to(ui.DatePickerRef.slot()),
        lambda cell: state(Date, cell).date,
        lambda date: nu.str(date.fallback("")),
    )


def _date_picker(
    value: DateArg | nu.StrArg | Unset = UNSET,
    label: nu.StrArg = "date_picker",
    target: nu.StrArg | Unset = UNSET,
) -> nu.Nu:
    """``value`` is a date, or a text like ``2026-12-30``."""
    return made_input(
        label,
        spec="nuspace.date_picker",
        version=DATE_PICKER.version,
        keep=lambda id: nu.Noop() if value is UNSET else state(Date, id).date.set(value),
        target=target,
    )


DATE_PICKER = Spec("date_picker", "0.1.0", date_picker)

DATE_PICKER_RECIPE = Recipe(
    "date_picker",
    "A date, picked from a calendar.",
    _date_picker,
    {"title": "Date picker", "icon": "lucide:calendar", "menu": "block"},
)
