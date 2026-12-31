"""A line of text."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nustd.ui as ui
from nu.lang import UNSET, Unset
from nucell.recipe import Recipe
from nucell.spec import Spec
from nucell_std.state import state
from nuspace.std.blocks.editor import CONTROL, made_editor
from nuspace.std.blocks.markdown import Text

from ._input import input_editor


if TYPE_CHECKING:
    import nu


__all__ = ["TEXT_INPUT", "TEXT_INPUT_RECIPE"]


def text_input() -> nu.Nu:
    """The line, kept live both ways."""
    return input_editor(
        CONTROL.to(ui.InputRef.slot()),
        lambda cell: state(Text, cell).text,
        lambda text: text.fallback(""),
    )


def _text_input(
    value: nu.StrArg = "",
    label: nu.StrArg = "",
    target: nu.StrArg | Unset = UNSET,
) -> nu.Nu:
    return made_editor(
        TEXT_INPUT,
        label,
        keep=lambda id: state(Text, id).text.set(value),
        target=target,
    )


TEXT_INPUT = Spec("text_input", "0.1.0", text_input)

TEXT_INPUT_RECIPE = Recipe(
    "text_input",
    "A line of text, the block's own or any other's.",
    _text_input,
    {"title": "Text input", "icon": "lucide:pen-tool", "group": "text", "is_block": True},
)
