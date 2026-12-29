"""An image, a video, a sound or any file, dropped in place. Each keeps one item of its kind."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv as kv
from nucell.recipe import Recipe
from nucell.spec import Spec
from nucell_std.entity import item
from nuspace.page import made
from nuspace.std.entities import Audio, File, Image, Video


if TYPE_CHECKING:
    from nuspace.std.entities import Seen


__all__ = ["AUDIO", "FILE", "IMAGE", "KEPT", "VIDEO"]


#: The key of the one item that a Block keeps.
KEPT = "value"


def _block(kind: type[Seen], name: str, title: str, icon: str, about: str) -> tuple[Spec, Recipe]:
    """The Spec and the Recipe of the Block over one item of ``kind``."""
    spec = Spec(name, "0.1.0", lambda: kind.form(item(kind, KEPT)))

    def recipe(blob: nu.StrArg = "", name: nu.StrArg = "", mime: nu.StrArg = "") -> nu.Nu:
        """``blob`` is one that is there already, with its own name and type when none are given."""

        def keep(id: nu.Ref) -> nu.Nu:
            def put(fields: nu.Ref) -> nu.Nu:
                return kv.atomic(item(kind, KEPT, id).set(fields))

            return nu.IfDo(nu.Str(blob) != "", nu.let(put, fields=kind.of(blob, name, mime)))

        return made(
            spec.name, cls=["block"], spec=f"nuspace.{spec.name}", version=spec.version, keep=keep
        )

    return spec, Recipe(name, about, recipe, {"title": title, "icon": icon, "menu": "block"})


IMAGE = _block(
    *(Image, "image", "Image", "lucide:image"),
    "An image dropped in place, kept as a file in the blob store.",
)

VIDEO = _block(
    *(Video, "video", "Video", "lucide:video"),
    "A video dropped in place, kept as a file in the blob store.",
)

AUDIO = _block(
    *(Audio, "audio", "Audio", "lucide:audio-lines"),
    "A sound dropped in place, kept as a file in the blob store.",
)

FILE = _block(
    *(File, "file", "File", "lucide:file"),
    "Any file dropped in place, kept as a file in the blob store.",
)
