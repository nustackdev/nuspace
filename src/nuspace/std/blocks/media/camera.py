"""A photo or a video that is taken in place.

The picture is as big as the camera. So once there is one, the camera waits
behind a button, and goes back there when it is closed without a new one.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv as kv
import nustd.ui as ui
from nu.lang import UNSET, Unset
from nucell.recipe import Recipe
from nucell.spec import Spec
from nucell_std.state import state
from nuspace.std.blocks.editor import CONTROL, Setting, made_editor
from nuspace.std.entities import Image, Video
from nuspace.std.entities.surface import draw, editing, slots

from ._file import file_editor, keeper


if TYPE_CHECKING:
    from nuspace.std.entities import Seen


__all__ = ["CAMERA", "CAMERA_RECIPE", "Shot"]


class Shot(nu.Shape):
    """What it keeps beside its photo and its video, one of each."""

    #: ``photo`` or ``video``.
    mode = kv.StrRef.slot()


class _Box(ui.Column):
    shown = ui.ColumnRef.slot(gap=2)
    again = ui.ButtonRef.slot(label="New photo", variant="secondary", size="sm")
    take = ui.CameraCaptureRef.slot(size="sm", max_duration=300)
    bar = ui.ProgressRef.slot(caption="Uploading")
    note = ui.TextRef.slot()


_BOX = CONTROL.to(_Box.slot(gap=2))
_MODES = [{"value": "photo", "label": "Photo"}, {"value": "video", "label": "Video"}]


def _taking(kept: Seen, mode: str) -> nu.Nu:
    """The camera in this mode, over what is ``kept`` of its kind."""
    box = _BOX
    tucked = nu.IfDo(
        nu.Str(kv.atomic(kept.blob.fallback(""))) != "",
        box.take.hide() >> box.again.display(),
        box.again.hide() >> box.take.display(),
    )
    first = (
        *(box.shown.init(), box.again.set_label(f"New {mode}"), box.again.hide()),
        *(box.take.set_mode(mode), box.bar.hide()),
    )
    show = draw(kept, slots(box.shown)) >> tucked
    return nu.ParallelAsync(
        nu.ReactEvery(box.again.on_click(), box.again.hide() >> box.take.display()),
        nu.ReactEvery(
            box.take.on_status(), lambda said: nu.IfDo(nu.Str(said["status"]) == "idle", tucked)
        ),
        editing(kept, box.take, box.bar, box.note, nu.Sequential(*first), show),
    )


def camera() -> nu.Nu:
    """The photo or the video, and the camera. What is taken is an upload, like a file that is dropped."""
    mode = state(Shot).mode
    control = ui.SegmentedControlRef.slot(options=_MODES, size="sm")
    # Another mode is another kind of file, so all of it begins again.
    setting = Setting("Mode", control, mode, "photo", lambda _: nu.Noop())

    def over(kind: type[Seen], mode: str) -> nu.Nu:
        return file_editor(kind, _BOX, lambda kept: _taking(kept, mode), [setting])

    return nu.ReconcileLatest(
        kv.atomic(mode.fallback("photo")),
        kv.atomic(mode.on_change()),
        lambda now: nu.IfDo(nu.Str(now) == "video", over(Video, "video"), over(Image, "photo")),
    )


def _camera(
    mode: nu.StrArg = "photo", label: nu.StrArg = "", target: nu.StrArg | Unset = UNSET
) -> nu.Nu:
    """``mode`` is ``photo`` or ``video``."""
    known = nu.List(["photo", "video"]).contains(mode)
    return made_editor(
        CAMERA,
        label,
        keep=lambda id: (
            nu.Ensure(known, "A camera takes a photo or a video, not ", mode, exc_cls=ValueError)
            >> state(Shot, id).mode.set(mode)
        ),
        target=target,
        keeps=lambda cell: nu.If(
            nu.Str(mode) == "video", keeper(Video).is_one(cell), keeper(Image).is_one(cell)
        ),
    )


CAMERA = Spec("camera", "0.1.0", camera)

CAMERA_RECIPE = Recipe(
    "camera",
    "A photo or a video taken in place, kept as a file in the blob store.",
    _camera,
    {"title": "Camera", "icon": "lucide:camera", "group": "media", "is_block": True},
)
