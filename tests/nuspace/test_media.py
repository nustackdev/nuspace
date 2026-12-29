"""Blobs and uploads in a real space, and the Blocks over them."""

from __future__ import annotations

import asyncio
import socket
import uuid

import httpx
import pytest
from opened import OpenedSpace
from window import Window, until

import nu
import nuspace
import nustd.kv as kv
from nucell.cell import Cell
from nucell.errors import Missing
from nucell.store import ROOT
from nucell_std.blob import Blobs
from nucell_std.entity import collection, item, search
from nucell_std.state import state
from nucell_std.state.refs import keys_of
from nuspace.std.blocks.media import KEPT, Shot
from nuspace.std.entities import Audio, File, Image, Video


pytestmark = pytest.mark.timeout(60)

PNG = b"\x89PNG\r\n\x1a\n" + bytes(range(256)) * 40
OURS = {"Sec-Fetch-Site": "same-origin"}
SCRIPT = b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>"


class Browser(Window):
    """A window that has files, and sends them up when it is asked, as the browser does."""

    def __init__(self, *args):
        super().__init__(*args)
        #: What was picked and is still there, by the path of its input.
        self.files = {}
        self._sending = set()

    async def pick(self, path, *files):
        """Put files, ``(name, mime, bytes)``, into the input at ``path``."""
        self.files[path] = self.files.get(path, []) + [
            {"key": uuid.uuid4().hex, "name": name, "mime": mime, "size": len(data)}
            | {"state": "picked", "data": data, "token": None}
            for name, mime, data in files
        ]
        await until(lambda: path in self.tree, "the input")
        await self.says(path, "change", value=self._value(path))

    def _value(self, path):
        held = [{k: v for k, v in f.items() if k != "data"} for f in self.files[path]]
        many = self.tree[path]["_"] == "UploadFiles"
        return held if many else held[0] if held else None

    def heard(self, frame):
        if frame.op == "remove":
            # An input that is gone holds nothing.
            for path in [path for path in self.files if path[: len(frame.ref)] == frame.ref]:
                self.files[path] = []
        if frame.op not in ("pull", "discard", "remove_file", "reset"):
            return
        files, key = self.files[frame.ref], (frame.payload or {}).get("key")
        chosen = files[:] if key is None else files[key : key + 1]
        if frame.op in ("remove_file", "reset"):
            self.files[frame.ref] = [file for file in files if file not in chosen]
            self.tree[frame.ref]["value"] = self._value(frame.ref)
            return
        for file in chosen:
            sending = asyncio.create_task(getattr(self, f"_{frame.op}")(frame, file))
            self._sending.add(sending)
            sending.add_done_callback(self._sending.discard)

    async def _pull(self, frame, file):
        about = {"key": file["key"], "rid": frame.payload["rid"], "size": file["size"]}
        if file["token"] is None:
            await self._tell(frame.ref, "progress", sent=file["size"] / 2, **about)
            base = self.url.split("/ws")[0].replace("ws:", "http:")
            async with httpx.AsyncClient(base_url=base) as http:
                said = await http.post(frame.payload["url"], content=file["data"], headers=OURS)
            assert said.status_code == 201
            file |= {"token": said.json()["token"], "state": "landed"}
            self.tree[frame.ref]["value"] = self._value(frame.ref)
        await self._tell(
            frame.ref, "upload", token=file["token"], state="landed", error="", **about
        )

    async def _discard(self, frame, file):
        about = {"key": file["key"], "rid": frame.payload["rid"], "token": file["token"]}
        await self._tell(frame.ref, "discard", **about)


async def page_with(space, *recipes):
    """A Page with a Block of each of these, ``(name, args)``, and the ids of all."""
    (page,) = await space.run(nuspace.add("nuspace.page", ROOT))
    blocks = [
        (await space.run(nuspace.add(f"nuspace.{name}", page, **args)))[0] for name, args in recipes
    ]
    return page, *blocks


async def drawn(window, page, block):
    """The path of the BlockRun of ``block``."""
    at = await until(lambda: window.run_of(page), "the Page")
    return await until(lambda: window.run_of(block, at), "the Block")


async def says(window, path, **props):
    """Wait until the node at ``path`` has these."""
    await until(lambda: props.items() <= window.tree.get(path, {}).items(), f"{props} of {path}")


def kept(kind, block, key=KEPT):
    """What a Block keeps, ``None`` for nothing."""
    held = item(kind, key, block)
    return kv.atomic(nu.If(held.exists(), held.extract(), None))


async def keeps(space, term):
    """What ``term`` yields, once that is something."""
    while not (value := await space.run(term)):
        await asyncio.sleep(0.05)
    return value


def uploads(space):
    """The files on their way."""
    area = space.root / ".nuspace/infra/uploads"
    return [path for path in area.rglob("*") if path.is_file()]


async def test_blobs_are_the_same_in_a_running_space_and_in_a_stopped_one(tmp_path):
    space = OpenedSpace(tmp_path / "it")
    async with space:
        blob = await space.run(Blobs.put(PNG, mime="image/png", name="cat.png"))
    file = space.root / ".nuspace/stores/blobs/blobs" / blob[:2] / blob
    assert file.read_bytes() == PNG
    second = await space.run(Blobs.put(b"later", mime="text/plain"))
    # What a server that was killed left there.
    left = space.root / ".nuspace/infra/uploads/old/file"
    left.parent.mkdir(parents=True)
    left.touch()
    async with space, httpx.AsyncClient(base_url=f"http://127.0.0.1:{space.port}") as http:
        assert not left.exists()
        assert (await http.get(f"/blobs/{blob}")).content == PNG
        assert (await http.get(f"/blobs/{second}")).content == b"later"


async def raw(space, sent, *, hang_up=False):
    """The whole answer to these bytes, sent as they are. ``hang_up`` waits for none."""

    def asked():
        with socket.create_connection(("127.0.0.1", space.port), timeout=20) as to:
            to.sendall(sent)
            return b"" if hang_up else to.makefile("rb").read()

    return await asyncio.to_thread(asked)


async def test_the_server_gives_blobs_and_nothing_else(tmp_path):
    space = OpenedSpace(tmp_path / "it")
    async with space, httpx.AsyncClient(base_url=f"http://127.0.0.1:{space.port}") as http:
        blob = await space.run(Blobs.put(b"0123456789", mime="video/mp4", name="../../a.mp4"))
        whole = await http.get(f"/blobs/{blob}")
        assert (whole.status_code, whole.content) == (200, b"0123456789")
        assert whole.headers["content-type"] == "video/mp4"
        part = await http.get(f"/blobs/{blob}", headers={"Range": "bytes=2-4"})
        assert (part.status_code, part.content) == (206, b"234")
        assert part.headers["content-range"] == "bytes 2-4/10"
        past = await http.get(f"/blobs/{blob}", headers={"Range": "bytes=10-"})
        assert past.status_code == 416
        assert (await http.get(f"/blobs/{'0' * 32}")).status_code == 404

        # Sent by hand, as a client tidies such paths up. The page answers what is no blob.
        for path in (f"{blob[:2]}/{blob}", f"{blob}.json", "../meta.json", "..%2f..%2fstore.db"):
            asked = f"GET /blobs/{path} HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n"
            answer = await raw(space, asked.encode())
            assert b"404" in answer.splitlines()[0] or b"<!doctype html>" in answer.lower()
            assert b"nuspace.local" not in answer
            assert b"SQLite" not in answer
            assert b"0123456789" not in answer

        # A name leads nowhere: it is only told. And nobody gives it a blob from outside.
        assert (await space.run(Blobs.meta(blob)))["name"] == "../../a.mp4"
        assert not [path for path in tmp_path.rglob("*") if "a.mp4" in path.name]
        assert (await http.post("/blobs", content=b"x", headers=OURS)).status_code in (404, 405)
        for sid in ("nobody", "..%2f..%2fspecs"):
            said = await http.post(f"/_nu/upload/{sid}", content=b"x", headers=OURS)
            assert said.status_code in (403, 404, 405)


@pytest.mark.parametrize("mime", ["text/html", "image/svg+xml", "text/xml", ""])
async def test_a_file_that_is_a_page_is_none_of_ours(tmp_path, mime):
    space = OpenedSpace(tmp_path / "it")
    async with space, httpx.AsyncClient(base_url=f"http://127.0.0.1:{space.port}") as http:
        blob = await space.run(Blobs.put(SCRIPT, mime=mime))
        for more in ({}, {"Range": "bytes=0-9"}):
            said = await http.get(f"/blobs/{blob}", headers=more)
            assert said.headers["content-security-policy"] == "sandbox"
            assert said.headers["x-content-type-options"] == "nosniff"
            assert said.headers["content-type"] == (mime or "application/octet-stream")


async def test_a_dropped_file_is_kept_shown_and_replaced(tmp_path):
    space = OpenedSpace(tmp_path / "it")
    async with space:
        page, block = await page_with(space, ("image", {}))
        async with Browser(space.port) as window, Window(space.port, "testing2") as other:
            box = (*await drawn(window, page, block), "field", "control")
            theirs = (*await drawn(other, page, block), "field", "control")
            drop, image = (*box, "drop"), (*box, "shown", "image")
            await says(window, drop, accept="image/*", prompt="Drop an image")

            await window.pick(drop, ("cat.png", "image/png", PNG))
            first = await keeps(space, kept(Image, block))
            assert first | {"blob": ""} == {
                **{"blob": "", "name": "cat.png", "mime": "image/png", "size": len(PNG)}
            }
            assert await space.run(Blobs.get(first["blob"])) == PNG
            src = f"/blobs/{first['blob']}"
            await says(window, image, src=src, alt="cat.png", download=f"{src}?download=1")
            await says(window, drop, prompt="Drop an image to replace it")
            await says(other, (*theirs, "shown", "image"), src=src)
            assert {"value": 0.5} in [
                frame.payload for frame in window.frames if frame.ref == (*box, "bar")
            ]
            await until(lambda: not window.files[drop], "the drop zone to be free")
            assert not uploads(space)

            # What it is decides how it is shown, not which Block it is in. The old blob stays.
            await window.pick(drop, ("cat.txt", "text/plain", b"meow"))
            await says(window, (*box, "shown", "file"), name="cat.txt", size=4)
            assert image not in window.tree
            assert await space.run(Blobs.has(first["blob"]))
        async with Window(space.port) as window:
            box = (*await drawn(window, page, block), "field", "control")
            await says(window, (*box, "shown", "file"), name="cat.txt")
    assert "failed" not in space.said.read_text()


async def test_an_upload_that_is_cut_off_leaves_nothing_and_the_next_one_comes(tmp_path):
    space = OpenedSpace(tmp_path / "it")
    async with space:
        page, block = await page_with(space, ("file", {}))
        async with Window(space.port) as window:
            box = (*await drawn(window, page, block), "field", "control")
            drop = (*box, "drop")
            await until(lambda: "prompt" in window.tree.get(drop, {}))
            picked = {"key": "a", "name": "a.bin", "mime": "", "size": 1000, "state": "picked"}
            await window.says(drop, "change", value=picked)
            asked = (await until(lambda: [f for f in window.frames if f.op == "pull"]))[0].payload
            head = "POST {} HTTP/1.1\r\nHost: x\r\nSec-Fetch-Site: same-origin\r\n"
            head = head.format(asked["url"]) + "Content-Length: 1000\r\n\r\n"
            await raw(space, head.encode() + b"x" * 500, hang_up=True)
            about = {"key": "a", "rid": asked["rid"], "token": None, "size": 1000}
            await window.says(drop, "upload", state="failed", error="network", **about)
            await until(lambda: "broke on the way" in window.tree[(*box, "note")]["value"])
            assert window.tree[(*box, "note")]["value"].startswith("Could not keep the file: ")
            await until(lambda: not uploads(space), "the half to go")
            assert await space.run(kept(File, block)) is None
            # This window goes in the middle of the next one.
            await window.says(drop, "change", value=picked)
            await until(lambda: len([f for f in window.frames if f.op == "pull"]) == 2)
        async with Browser(space.port) as window:
            drop = (*await drawn(window, page, block), "field", "control", "drop")
            await window.pick(drop, ("b.bin", "", b"whole"))
            assert (await keeps(space, kept(File, block)))["name"] == "b.bin"
    assert not list((space.root / ".nuspace/stores/blobs/tmp").iterdir())
    assert "failed" not in space.said.read_text()


async def test_a_gallery_keeps_all_that_is_dropped_until_it_is_removed(tmp_path):
    space = OpenedSpace(tmp_path / "it")
    async with space:
        old = await space.run(Blobs.put(b"old", mime="audio/wav", name="old.wav"))
        page, block = await page_with(space, ("gallery", {"blobs": [old]}))
        held = kv.atomic(keys_of(collection(File, block)))
        async with Browser(space.port) as window:
            body = (*await drawn(window, page, block), "body")
            grid = (*body, "grid")
            await says(window, (*grid, old, "shown", "audio"), src=f"/blobs/{old}")
            files = ("a.png", "image/png", PNG), ("b.webm", "video/webm", b"video")
            await window.pick((*body, "drop"), *files)
            await until(lambda: not window.files[(*body, "drop")], "the files to be taken")
            # They come at once, so either may be the first.
            _, *new = await space.run(held)
            types = {(await space.run(Blobs.meta(blob)))["mime"]: blob for blob in new}
            a, b = types["image/png"], types["video/webm"]
            await says(window, (*grid, a, "shown", "image"), src=f"/blobs/{a}")
            await says(window, (*grid, b, "shown", "video"), src=f"/blobs/{b}")
            assert not [path for path in window.tree if path[-1].startswith("upload-")]
            assert not uploads(space)

            await window.says((*grid, a, "delete"), "click")
            await until(lambda: (*grid, a) not in window.tree, "the tile to go")
            assert await space.run(held) == [old, b]
            assert await space.run(Blobs.has(a))
    assert "failed" not in space.said.read_text()


async def test_a_file_block_shows_and_replaces_the_file_of_another(tmp_path):
    space = OpenedSpace(tmp_path / "it")
    async with space:
        blob = await space.run(Blobs.put(PNG, mime="image/png", name="cat.png"))
        page, first, second, sound, notes = await page_with(
            *(space, ("image", {"blob": blob}), ("image", {"label": "The same cat"})),
            *(("audio", {}), ("markdown", {})),
        )
        for wrong, error in ((sound, ValueError), (notes, ValueError), ("nope", Missing)):
            with pytest.raises(error):
                await space.run(nuspace.add("nuspace.image", page, target=wrong))
        (camera,) = await space.run(nuspace.add("nuspace.camera", page, target=first))
        async with Browser(space.port) as window:
            theirs, field, taken = [
                (*await drawn(window, page, each), "field") for each in (first, second, camera)
            ]
            shown, drop = ("control", "shown", "image"), (*field, "control", "drop")
            row = (*field, "actions", "item", "block")
            await says(window, field, label="The same cat")
            await says(window, (*taken, *shown), src=f"/blobs/{blob}")
            await says(window, drop, prompt="Drop an image")
            await window.says((*row, "control"), "change", value="../image")
            await says(window, (*field, *shown), src=f"/blobs/{blob}")

            # Another kind, no file at all, and nothing there.
            for asked in ("../audio", "../markdown", "../nope"):
                await window.says((*row, "control"), "change", value=asked)
                await says(window, row, error=f"No image block at {asked}")
            await window.pick(drop, ("dog.png", "image/png", PNG[::-1]))
            await until(lambda: window.tree.get((*theirs, *shown), {}).get("alt") == "dog.png")
            assert (await space.run(kept(Image, first)))["name"] == "dog.png"
            assert await space.run(kept(Image, second)) is None

            # One that has no file yet is one too.
            await window.says((*row, "control"), "change", value=camera)
            await until(lambda: (*field, *shown) not in window.tree, "the image to go")
            await says(window, row, error="")
            await window.says((*row, "control"), "change", value=first)
            await says(window, (*field, *shown), alt="dog.png")

            # Removed, there is nothing to see or to drop on, until it is back.
            await space.run(Cell.from_id(first).detach())
            await says(window, field, error="The block it edits was removed")
            assert drop not in window.tree
            await space.run(Cell.from_id(page).append(first))
            await says(window, (*field, *shown), alt="dog.png")
            await says(window, field, error="")
            await window.says((*row, "control"), "change", value="")
            await says(window, drop, prompt="Drop an image")
            assert (*field, *shown) not in window.tree
    assert "failed" not in space.said.read_text()


async def test_a_camera_takes_what_it_is_set_to(tmp_path):
    space = OpenedSpace(tmp_path / "it")
    async with space:
        old = await space.run(Blobs.put(PNG[::-1], mime="image/png"))
        page, block, image = await page_with(
            space, ("camera", {"mode": "video"}), ("image", {"blob": old})
        )
        with pytest.raises(ValueError, match="a photo or a video, not film"):
            await space.run(nuspace.add("nuspace.camera", page, mode="film"))
        async with Browser(space.port) as window, Window(space.port, "testing2") as other:
            field = (*await drawn(window, page, block), "field")
            box, take = (*field, "control"), (*field, "control", "take")
            theirs = (*await drawn(other, page, block), "field")
            switch = ("actions", "settings", "mode", "control")
            await says(other, (*theirs, *switch), value="video")
            await says(window, take, mode="video")
            await window.pick(take, ("take.webm", "video/webm", b"video"))
            video = await keeps(space, kept(Video, block))
            await says(window, (*box, "shown", "video"), src=f"/blobs/{video['blob']}")
            await other.says((*theirs, *switch), "change", value="photo")
            await says(window, take, mode="photo")
            await says(window, (*field, *switch), value="photo")
            assert await space.run(kv.atomic(nu.Object(state(Shot, block).mode))) == "photo"
            # Its photo is another one, which there is none of yet.
            await until(lambda: (*box, "shown", "video") not in window.tree)
            assert await space.run(kept(Image, block)) is None

            # An image Block keeps photos and no videos.
            await window.says(
                (*field, "actions", "item", "block", "control"), "change", value=image
            )
            shown = (*box, "shown", "image")
            await says(window, shown, src=f"/blobs/{old}")
            await window.pick(take, ("take.png", "image/png", PNG))
            await says(window, shown, alt="take.png")
            assert (await space.run(kept(Image, image)))["name"] == "take.png"
            await window.says((*field, *switch), "change", value="video")
            await says(window, field, error="The block it edits is no video block")
            assert take not in window.tree
            await space.run(kv.atomic(state(Shot, block).mode.set("photo")))
            await says(window, shown, alt="take.png")
            await says(window, field, error="")
    assert "failed" not in space.said.read_text()


async def test_a_recipe_takes_a_blob_and_a_kind_finds_it(tmp_path):
    space = OpenedSpace(tmp_path / "it")
    async with space:
        pass
    blob = await space.run(Blobs.put(PNG, mime="image/png", name="cat photo.png"))
    named = {"blob": blob, "name": "Basil.webp", "mime": "image/webp"}
    page, own, given, sound = await page_with(
        space, ("image", {"blob": blob}), ("image", named), ("audio", {})
    )
    assert await space.run(kept(Image, own)) == {
        **{"blob": blob, "name": "cat photo.png", "mime": "image/png", "size": len(PNG)}
    }
    assert await space.run(kept(Image, given)) == {**named, "size": len(PNG)}
    assert await space.run(kept(Audio, sound)) is None
    with pytest.raises(LookupError):
        await space.run(nuspace.add("nuspace.image", page, blob="0" * 32))

    async def found(**question):
        said = await space.run(kv.atomic(search(Image, **question)))
        return [hit["cell"] for hit in said["hits"]]

    assert await found() == [own, given]
    assert await found(text="PHOTO") == [own]
    assert await found(text="phot") == []
    assert await found(type="image") == [own, given]
    assert await found(type="image/webp") == [given]
    line = await space.run(kv.atomic(Image.str(item(Image, KEPT, own))))
    assert line == "cat photo.png · 10.2 KB"
