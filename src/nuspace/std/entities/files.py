"""``File``, ``Image``, ``Video`` and ``Audio``: files that are kept, and how a person sees and gives one."""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

import nu
import nustd.ui as ui
from nucell_std.blob import Stored
from nucell_std.entity import Entity

from .surface import FORM, Box, draw, form, slots


if TYPE_CHECKING:
    from typing_extensions import Self


__all__ = ["Audio", "File", "Image", "Seen", "Video"]


class _Asked(nu.Shape):
    text = ui.InputRef.slot(placeholder="Search by text")
    type = ui.FieldRef.slot(label="Type")


class Seen(Stored):
    """What all these kinds add to a stored file: a form, and how it is shown. No kind by itself."""

    #: What its form takes, and says while there is no file, and once there is one.
    accept: ClassVar[str]
    empty: ClassVar[str]
    filled: ClassVar[str]

    @classmethod
    def search_form(cls) -> nu.Nu:
        """An input for each keyword of :meth:`match`."""
        type = _Asked.type.control.to(ui.InputRef.slot(placeholder="Anything"))
        return _Asked.text.init() >> type.init()

    @classmethod
    def form(cls, item: Self, box: Box = FORM) -> nu.Nu:
        """The file, and a drop zone for one that replaces it, in ``box``. It never ends by itself."""
        return form(item, box, accept=cls.accept, empty=cls.empty, filled=cls.filled)

    @classmethod
    def render(cls, item: Self) -> nu.Nu:
        """The file as its type is shown."""
        return draw(item, slots(ui.ColumnRef("file")))


class File(Seen, Entity, name="nuspace.File"):
    """Any file."""

    accept, empty, filled = "", "Drop a file", "Drop a file to replace it"


class Image(Seen, Entity, name="nuspace.Image"):
    """An image."""

    accept, empty, filled = "image/*", "Drop an image", "Drop an image to replace it"


class Video(Seen, Entity, name="nuspace.Video"):
    """A video."""

    accept, empty, filled = "video/*", "Drop a video", "Drop a video to replace it"


class Audio(Seen, Entity, name="nuspace.Audio"):
    """A sound."""

    accept, empty, filled = "audio/*", "Drop a sound", "Drop a sound to replace it"
