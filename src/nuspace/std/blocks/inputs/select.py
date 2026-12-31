"""One of a few options."""

from __future__ import annotations

import nu
import nustd.kv as kv
import nustd.ui as ui
from nu.lang import UNSET, Unset
from nucell.recipe import Recipe
from nucell.spec import Spec
from nucell_std.state import state
from nuspace.std.blocks.editor import CONTROL, Setting, made_editor
from nuspace.std.blocks.markdown import Text

from ._input import input_editor


__all__ = ["SELECT", "SELECT_RECIPE", "Choice"]


class Choice(nu.Shape):
    """What a select keeps of its own. The option that is picked is a :class:`Text`."""

    options = kv.PrimitiveListRef.slot()


def select() -> nu.Nu:
    """The options and the one picked, kept live both ways."""
    control = CONTROL.to(ui.SelectRef.slot(placeholder="Pick one"))
    tags = ui.TagInputRef.slot(placeholder="Add an option", size="sm")
    return input_editor(
        control,
        lambda cell: state(Text, cell).text,
        lambda text: text.fallback(""),
        [Setting("Options", tags, state(Choice).options, [], control.set_options)],
    )


def _select(
    value: nu.StrArg = "",
    label: nu.StrArg = "",
    options: nu.ListArg[str] = ("One", "Two", "Three"),
    target: nu.StrArg | Unset = UNSET,
) -> nu.Nu:
    return made_editor(
        SELECT,
        label,
        keep=lambda id: (
            state(Text, id).text.set(value) >> state(Choice, id).options.set(nu.list(options))
        ),
        target=target,
    )


SELECT = Spec("select", "0.1.0", select)

SELECT_RECIPE = Recipe(
    "select",
    "One option of a list, its options under Config.",
    _select,
    {"title": "Select", "icon": "lucide:list", "group": "inputs", "is_block": True},
)
