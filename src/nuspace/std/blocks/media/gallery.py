"""Images, videos and sounds in a grid, the newest first. Each is a ``File`` item, by the id of its blob."""

from __future__ import annotations

import nu
import nustd.kv as kv
import nustd.ui as ui
from nucell.recipe import Recipe
from nucell.spec import Spec
from nucell_std.entity import collection, item
from nucell_std.state.refs import keys_of
from nuspace.page import made
from nuspace.std.entities import File
from nuspace.std.entities.surface import draw, slots, store


__all__ = ["GALLERY", "GALLERY_RECIPE"]


#: All of one shape, so the grid lines up.
_IMAGE = {"fit": "cover", "aspect": "4/3", "radius": "md", "zoom": True}
_VIDEO = {"aspect": "16/9", "radius": "md"}


class _Tile(ui.Column):
    """A file."""

    shown = ui.ColumnRef.slot()
    delete = ui.ButtonRef.slot(label="Remove", icon="trash-2", variant="ghost", size="sm")


class _Pending(ui.Column):
    """A file on its way."""

    name = ui.TextRef.slot(value="")
    bar = ui.ProgressRef.slot(caption="Uploading")


class _Body(ui.Column):
    drop = ui.UploadFilesRef.slot(
        accept="image/*,video/*,audio/*", prompt="Drop images, videos or sound"
    )
    grid = ui.GridRef.slot(min_cell_width=240, gap=3)


class _Gallery(nu.Shape):
    body = _Body.slot(gap=3)


_DROP, _GRID = _Gallery.body.drop, _Gallery.body.grid


def _tile(id: nu.Ref) -> nu.Nu:
    """The tile of one file, for as long as this runs. Removing it leaves the blob."""
    kept, tile = item(File, id), _GRID[nu.Str(id)].to(_Tile.slot(gap=2))
    shown = draw(kept, slots(tile.shown, image=_IMAGE, video=_VIDEO))
    live = (
        _GRID.insert(tile, at=0)
        >> tile.shown.init()
        >> tile.delete.init()
        >> nu.ParallelAsync(
            nu.ReactEvery(tile.delete.on_click(), kv.atomic(kept.erase())),
            nu.Reconcile(kv.atomic(kept.on_change()), shown),
        )
    )
    # The window may be gone by then.
    return nu.TryCatch(live, finally_=nu.TryCatch(_GRID.remove(nu.Str(id)), catch=nu.Noop()))


def _pending(key: nu.Nu) -> _Pending:
    return _GRID[nu.Str("upload-") + key].to(_Pending.slot(gap=2))


def _start() -> nu.Nu:
    """Ask the browser for all files, and show a tile for each that is new or failed before."""

    def one(entry: nu.Ref) -> nu.Nu:
        file = nu.Dict(entry)
        tile = _pending(file["key"])
        begun = (
            _GRID.insert(tile, at=0)
            >> tile.name.set(file["name"])
            >> tile.bar.set(0.0, caption="Uploading")
        )
        return nu.IfDo(nu.List(["picked", "failed"]).contains(file["state"]), begun)

    # All at once and not each by its place, which changes as the first ones are kept.
    return nu.ForEachDo(nu.Iter(_DROP), one) >> _DROP.pull()


def _moved(said: nu.Ref) -> nu.Nu:
    size = nu.Float(said["size"])
    share = nu.Float(said["sent"]) / size
    return nu.IfDo(size > 0, _pending(said["key"]).bar.set_value(share))


def _landed(said: nu.Ref) -> nu.Nu:
    """Keep a file that has come, or say on its tile why it has not."""
    key, tile = said["key"], _pending(said["key"])

    def failed(why: nu.Nu) -> nu.Nu:
        return tile.bar.set(0.0, caption=nu.Str("Failed: ") + nu.str(why))

    def keep(at: nu.Ref, files: nu.Ref) -> nu.Nu:
        given = _DROP.file(nu.Int(at))
        stored = store(given, nu.List(files)[at], lambda id: item(File, id))
        done = _GRID.remove(nu.Str("upload-") + key) >> given.discard() >> _DROP.remove(nu.Int(at))
        storing = tile.bar.set(1.0, caption="Storing", indeterminate=True)
        return nu.TryCatch(storing >> stored >> done, catch=failed)

    def find(files: nu.Ref) -> nu.Nu:
        keys = nu.List(files).iter().map(lambda file: file["key"]).to_list()
        # Reading a file tells once more that it has come. By then it is kept and gone from here.
        return nu.IfDo(keys.contains(key), nu.let(lambda at: keep(at, files), at=keys.index(key)))

    return nu.IfDo(
        nu.Str(said["state"]) == "landed", nu.let(find, files=_DROP), failed(said["error"])
    )


def gallery() -> nu.Nu:
    """The drop zone, and a tile for each file."""
    files = collection(File)
    # Listens before anything is drawn: a file that nobody hears of is lost.
    return nu.ParallelAsync(
        nu.ReactEvery(_DROP.on_change(), _start()),
        nu.ReactEvery(_DROP.on_progress(), _moved),
        nu.ReactEvery(_DROP.on_upload(), _landed),
        _DROP.init()
        >> _GRID.init()
        >> nu.ReconcileLatestEach(
            kv.atomic(keys_of(files)), kv.atomic(files.on_children_change()), _tile
        ),
    )


def _gallery(blobs: nu.ListArg[str] = ()) -> nu.Nu:
    """``blobs`` are the ids of those it starts with, the newest last."""

    def keep(id: nu.Ref) -> nu.Nu:
        def one(blob: nu.Ref) -> nu.Nu:
            return nu.let(
                lambda fields: kv.atomic(item(File, blob, id).set(fields)), fields=File.of(blob)
            )

        return nu.ForEachDo(blobs, one)

    return made(
        "gallery", cls=["block"], spec="nuspace.gallery", version=GALLERY.version, keep=keep
    )


GALLERY = Spec("gallery", "0.1.0", gallery)

GALLERY_RECIPE = Recipe(
    "gallery",
    "Images, videos and sound dropped in a grid, kept as files.",
    _gallery,
    {"title": "Gallery", "icon": "lucide:images", "group": "media", "is_block": True},
)
