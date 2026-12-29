"""A photo or a video that is taken in place.

The picture is as big as the camera. So once there is one, the camera waits
behind a button, and goes back there when it is closed without a new one.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv as kv
import nustd.ui as ui
from nucell.recipe import Recipe
from nucell.spec import Spec
from nucell_std.entity import item
from nucell_std.state import state
from nuspace.page import made
from nuspace.std.entities import Image, Video
from nuspace.std.entities.surface import draw, editing, slots

from .single import KEPT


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


class _Camera(nu.Shape):
    box = _Box.slot(gap=2)


def _taking(kind: type[Seen], mode: str) -> nu.Nu:
    """The camera in this mode, over the item that it keeps of ``kind``."""
    box, kept = _Camera.box, item(kind, KEPT)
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
    return nu.ReconcileLatest(
        kv.atomic(mode.fallback("photo")),
        kv.atomic(mode.on_change()),
        lambda now: nu.IfDo(
            nu.Str(now) == "video", _taking(Video, "video"), _taking(Image, "photo")
        ),
    )


def _camera(mode: nu.StrArg = "photo") -> nu.Nu:
    """``mode`` is ``photo`` or ``video``."""
    known = nu.List(["photo", "video"]).contains(mode)
    return made(
        "camera",
        cls=["block"],
        spec="nuspace.camera",
        version=CAMERA.version,
        keep=lambda id: (
            nu.Ensure(known, "A camera takes a photo or a video, not ", mode, exc_cls=ValueError)
            >> kv.atomic(state(Shot, id).mode.set(mode))
        ),
    )


CAMERA = Spec("camera", "0.1.0", camera)

CAMERA_RECIPE = Recipe(
    "camera",
    "A photo or a video taken in place, kept as a file in the blob store.",
    _camera,
    {"title": "Camera", "icon": "lucide:camera", "menu": "block"},
)
