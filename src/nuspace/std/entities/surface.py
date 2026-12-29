"""How a file is shown, by its type, and how one is taken in: what the kinds of files and the media Blocks draw with.

A file that somebody drops stays in the browser until it is asked for. Then it
goes up into the directory of the uploads, from there into ``Blobs``, and the
item names its blob. So all who show the item show the file.

A new file is a new blob. The one it replaces stays, for whoever has its id.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

import nu
import nustd.kv as kv
import nustd.ui as ui
from nucell_std.blob import Blobs, blobs


if TYPE_CHECKING:
    from collections.abc import Callable

    from nucell_std.blob import Stored


__all__ = ["FORM", "Box", "Slots", "draw", "editing", "form", "keeping", "kind", "slots", "store"]


#: What a file is drawn as, by the first part of its type. Any other is a ``FILE``.
IMAGE, VIDEO, AUDIO, FILE = "image", "video", "audio", "file"


def kind(mime: nu.StrArg) -> nu.Str:
    """What a file of this type is drawn as: ``image``, ``video``, ``audio`` or ``file``."""
    first = nu.Str(mime).lower().split("/")[0]
    return nu.Str(nu.If(nu.List([IMAGE, VIDEO, AUDIO]).contains(first), first, FILE))


class Slots(NamedTuple):
    """Where a file is drawn, one for each way."""

    image: ui.ImageRef
    video: ui.VideoRef
    audio: ui.AudioRef
    file: ui.FileRef


def slots(
    under: ui.ColumnRef,
    image: dict[str, object] | None = None,
    video: dict[str, object] | None = None,
) -> Slots:
    """The slots in this column. Only what is drawn is there, so no empty player shows.

    Args:
        under: The column.
        image: How an image looks, when not as large as there is room.
        video: How a video looks.
    """
    image = image or {"fit": "contain", "radius": "md", "zoom": True}
    return Slots(
        image=under[IMAGE].to(ui.ImageRef.slot(**image)),
        video=under[VIDEO].to(ui.VideoRef.slot(**(video or {"radius": "md"}))),
        audio=under[AUDIO].to(ui.AudioRef.slot()),
        file=under[FILE].to(ui.FileRef.slot()),
    )


def draw(item: Stored, at: Slots) -> nu.Nu:
    """The file of ``item`` in the slot for its type, and nothing in the others. One without a blob draws nothing."""

    def drawn(read: nu.Ref) -> nu.Nu:
        held = nu.Dict(read)
        id, name, mime = nu.Str(held["blob"]), held["name"], held["mime"]
        src, saved = blobs.url(id), blobs.url(id, download=True)
        ways = {
            IMAGE: at.image.set_src(src) >> at.image.set_alt(name) >> at.image.set_download(saved),
            VIDEO: at.video.set_src(src) >> at.video.set_download(saved),
            AUDIO: at.audio.set(src, title=name) >> at.audio.set_download(saved),
            FILE: at.file.set(src, name=name, size=held["size"], mime=mime, download=saved),
        }

        def cleared(but: str = "") -> nu.Nu:
            return nu.Sequential(*(getattr(at, way).erase() for way in ways if way != but))

        cases = {way: cleared(way) >> shown for way, shown in ways.items()}
        return nu.IfDo(id == "", cleared(), nu.SwitchDo(kind(mime), cases))

    read = nu.Dict.of(
        blob=item.blob.fallback(""),
        name=item.name.fallback(""),
        mime=item.mime.fallback(""),
        size=item.size.fallback(None),
    )
    return nu.let(drawn, read=kv.atomic(read))


def store(given: ui.UploadFileRef, picked: nu.Ref, item: Callable[[nu.Ref], Stored]) -> nu.Nu:
    """The file in ``given`` into ``Blobs`` as it comes, and then into an item.

    Args:
        given: Where it is, any ref with the ``open()`` of an upload.
        picked: What the browser says of it.
        item: From the id of its blob to the item.
    """
    file = nu.Dict(picked)

    def kept(id: nu.Ref) -> nu.Nu:
        fields = nu.Dict.of(blob=id, name=file["name"], mime=file["mime"], size=file["size"])
        return kv.atomic(item(id).set(fields))

    return nu.let(kept, id=Blobs.put_stream(given.open(), mime=file["mime"], name=file["name"]))


def keeping(item: Stored, given: ui.UploadFileRef, bar: ui.ProgressRef, note: ui.TextRef) -> nu.Nu:
    """Keep in ``item`` each file that somebody puts into ``given``. It never ends by itself.

    Args:
        item: Where it is kept.
        given: A drop zone for one file, or a mic or a camera.
        bar: Shows how much of it is there.
        note: Says why one could not be kept.
    """

    def keep(picked: nu.Ref) -> nu.Nu:
        name = nu.Str(nu.Dict(picked)["name"])
        going = bar.display() >> note.set("") >> bar.set(0.0, caption=nu.Str("Uploading ") + name)
        # Once it is kept the browser lets it go, ready for the next.
        done = bar.hide() >> given.discard() >> given.reset()
        return nu.TryCatch(
            going >> store(given, picked, lambda _: item) >> done,
            catch=lambda error: (
                bar.hide() >> note.set(nu.Str("Could not keep the file: ") + nu.str(error))
            ),
        )

    def moved(said: nu.Ref) -> nu.Nu:
        size = nu.Float(said["size"])
        return nu.IfDo(size > 0, bar.set_value(nu.Float(said["sent"]) / size))

    # Reset, or cleared by a person, it holds nothing.
    picked = nu.IfDo(nu.Not(nu.IsNull(given)), nu.let(keep, picked=given))
    return nu.ParallelAsync(
        nu.ReactLatest(given.on_change(), picked),
        nu.ReactEvery(given.on_progress(), moved),
    )


def editing(
    item: Stored,
    given: ui.UploadFileRef,
    bar: ui.ProgressRef,
    note: ui.TextRef,
    first: nu.Nu,
    show: nu.Nu,
) -> nu.Nu:
    """:func:`keeping`, and ``show`` at first and on each change of ``item``. It never ends by itself.

    Args:
        item: As for :func:`keeping`.
        given: As for :func:`keeping`.
        bar: As for :func:`keeping`.
        note: As for :func:`keeping`.
        first: Draws all of it, once.
        show: Draws the item.
    """
    # Listens before anything is drawn: a file that nobody hears of is lost.
    shown = first >> nu.Reconcile(kv.atomic(item.on_change()), show)
    return nu.ParallelAsync(keeping(item, given, bar, note), shown)


class Box(ui.Column):
    """A file, and the drop zone for another."""

    shown = ui.ColumnRef.slot(gap=2)
    bar = ui.ProgressRef.slot(caption="Uploading")
    drop = ui.UploadFileRef.slot(size="sm")
    note = ui.TextRef.slot()


class _Form(nu.Shape):
    box = Box.slot(gap=2)


#: Where a form is drawn when nobody says.
FORM = _Form.box


def form(
    item: Stored, box: Box = FORM, *, accept: nu.StrArg, empty: nu.StrArg, filled: nu.StrArg
) -> nu.Nu:
    """The file of ``item``, and a drop zone for one that replaces it. It never ends by itself.

    Args:
        item: It may hold nothing yet, then the first file makes it.
        box: Where it is drawn.
        accept: What the drop zone takes, ``image/*`` for example, ``""`` for all.
        empty: What it says while there is no file.
        filled: What it says once there is one.
    """
    first = box.shown.init() >> box.bar.hide() >> box.drop.set_accept(accept)
    held = nu.Str(kv.atomic(item.blob.fallback("")))
    prompt = box.drop.set_prompt(nu.If(held == "", empty, filled))
    show = draw(item, slots(box.shown)) >> prompt
    return editing(item, box.drop, box.bar, box.note, first, show)
