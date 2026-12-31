"""An image, a video, a sound or any file, dropped in place. Each keeps one item of its kind."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
from nu.lang import UNSET, Unset
from nucell.recipe import Recipe
from nucell.spec import Spec
from nucell_std.entity import item
from nuspace.std.blocks.editor import CONTROL, made_editor
from nuspace.std.entities import Audio, File, Image, Video
from nuspace.std.entities.surface import Box

from ._file import KEPT, file_editor, keeper


if TYPE_CHECKING:
    from nuspace.std.entities import Seen


__all__ = [
    "AUDIO",
    "AUDIO_RECIPE",
    "FILE",
    "FILE_RECIPE",
    "IMAGE",
    "IMAGE_RECIPE",
    "VIDEO",
    "VIDEO_RECIPE",
]


_BOX = CONTROL.to(Box.slot(gap=2))


def _block(kind: type[Seen], name: str, title: str, icon: str, about: str) -> tuple[Spec, Recipe]:
    """The Spec and the Recipe of the Block over one item of ``kind``."""
    spec = Spec(name, "0.1.0", lambda: file_editor(kind, _BOX, lambda item: kind.form(item, _BOX)))

    def recipe(
        blob: nu.StrArg = "",
        name: nu.StrArg = "",
        mime: nu.StrArg = "",
        label: nu.StrArg = "",
        target: nu.StrArg | Unset = UNSET,
    ) -> nu.Nu:
        """``blob`` is one that is there already, with its own name and type when none are given."""

        def keep(id: nu.Ref) -> nu.Nu:
            def put(fields: nu.Ref) -> nu.Nu:
                return item(kind, KEPT, id).set(fields)

            return nu.IfDo(nu.Str(blob) != "", nu.let(put, fields=kind.of(blob, name, mime)))

        return made_editor(spec, label, keep=keep, target=target, keeps=keeper(kind).is_one)

    return spec, Recipe(
        name, about, recipe, {"title": title, "icon": icon, "group": "media", "is_block": True}
    )


IMAGE, IMAGE_RECIPE = _block(
    *(Image, "image", "Image", "lucide:image"),
    "An image dropped in place, kept as a file in the blob store.",
)

VIDEO, VIDEO_RECIPE = _block(
    *(Video, "video", "Video", "lucide:video"),
    "A video dropped in place, kept as a file in the blob store.",
)

AUDIO, AUDIO_RECIPE = _block(
    *(Audio, "audio", "Audio", "lucide:audio-lines"),
    "A sound dropped in place, kept as a file in the blob store.",
)

FILE, FILE_RECIPE = _block(
    *(File, "file", "File", "lucide:file"),
    "Any file dropped in place, kept as a file in the blob store.",
)
