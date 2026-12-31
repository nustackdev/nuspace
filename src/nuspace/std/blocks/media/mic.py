"""A sound that is recorded in place, and plays above the recorder. The next one replaces it."""

from __future__ import annotations

import nu
import nustd.ui as ui
from nu.lang import UNSET, Unset
from nucell.recipe import Recipe
from nucell.spec import Spec
from nuspace.std.blocks.editor import CONTROL, made_editor
from nuspace.std.entities import Audio
from nuspace.std.entities.surface import draw, editing, slots

from ._file import file_editor, keeper


__all__ = ["MIC", "MIC_RECIPE"]


class _Box(ui.Column):
    shown = ui.ColumnRef.slot(gap=2)
    take = ui.MicCaptureRef.slot(size="sm", max_duration=600)
    bar = ui.ProgressRef.slot(caption="Uploading")
    note = ui.TextRef.slot()


_BOX = CONTROL.to(_Box.slot(gap=2))


def _edit(kept: Audio) -> nu.Nu:
    first = _BOX.shown.init() >> _BOX.take.init() >> _BOX.bar.hide()
    return editing(kept, _BOX.take, _BOX.bar, _BOX.note, first, draw(kept, slots(_BOX.shown)))


def mic() -> nu.Nu:
    """The sound and the recorder. What is taken is an upload, like a file that is dropped."""
    return file_editor(Audio, _BOX, _edit)


def _mic(label: nu.StrArg = "", target: nu.StrArg | Unset = UNSET) -> nu.Nu:
    return made_editor(
        MIC, label, keep=lambda _: nu.Noop(), target=target, keeps=keeper(Audio).is_one
    )


MIC = Spec("mic", "0.1.0", mic)

MIC_RECIPE = Recipe(
    "mic",
    "A sound recorded in place, kept as a file in the blob store.",
    _mic,
    {"title": "Microphone", "icon": "lucide:mic", "group": "media", "is_block": True},
)
