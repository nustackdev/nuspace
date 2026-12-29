"""A sound that is recorded in place, and plays above the recorder. The next one replaces it."""

from __future__ import annotations

import nu
import nustd.ui as ui
from nucell.recipe import Recipe
from nucell.spec import Spec
from nucell_std.entity import item
from nuspace.page import made
from nuspace.std.entities import Audio
from nuspace.std.entities.surface import draw, editing, slots

from .single import KEPT


__all__ = ["MIC", "MIC_RECIPE"]


class _Box(ui.Column):
    shown = ui.ColumnRef.slot(gap=2)
    take = ui.MicCaptureRef.slot(size="sm", max_duration=600)
    bar = ui.ProgressRef.slot(caption="Uploading")
    note = ui.TextRef.slot()


class _Mic(nu.Shape):
    box = _Box.slot(gap=2)


def mic() -> nu.Nu:
    """The sound and the recorder. What is taken is an upload, like a file that is dropped."""
    box, kept = _Mic.box, item(Audio, KEPT)
    first = box.shown.init() >> box.take.init() >> box.bar.hide()
    return editing(kept, box.take, box.bar, box.note, first, draw(kept, slots(box.shown)))


def _mic() -> nu.Nu:
    return made("mic", cls=["block"], spec="nuspace.mic", version=MIC.version)


MIC = Spec("mic", "0.1.0", mic)

MIC_RECIPE = Recipe(
    "mic",
    "A sound recorded in place, kept as a file in the blob store.",
    _mic,
    {"title": "Microphone", "icon": "lucide:mic", "menu": "block"},
)
