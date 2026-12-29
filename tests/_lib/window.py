"""A browser window without a browser: it speaks the frames, and keeps the tree they make."""

from __future__ import annotations

import asyncio
import random
import socket
import time

import websockets

from nustd.ui.core.protocol import Frame, decode, encode


__all__ = ["PATIENCE", "Window", "free_port", "until"]


#: Seconds a step may take on a very busy machine. Reached only when something is broken.
PATIENCE = 20


def free_port():
    """A free port that the system gives to nobody else until it is used: below those it hands out."""
    while True:
        port = random.randrange(20000, 32000)  # noqa: S311
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", port)):
                return port


async def until(said, what="it"):
    """Wait until ``said()`` is true, and return what it said."""
    end = time.monotonic() + PATIENCE
    while not (value := said()):
        assert time.monotonic() < end, f"{what} never came"
        await asyncio.sleep(0.01)
    return value


class Window:
    """One window. ``tree`` has the props of each node by its path, and its type under ``_``.

    ``address`` is what the address bar says.
    """

    def __init__(self, port, tab="testing1", address="/"):
        self.url = f"ws://127.0.0.1:{port}/ws?tab={tab}"
        self.address = address
        self.tree, self.watched = {}, set()
        #: The answers of the server, and the paths it read.
        self.commands, self.read = [], []
        #: What it answers a read of a field with, by its name. ``None`` for one that isn't here.
        self.fields = {}
        #: Every frame so far.
        self.frames = []

    async def __aenter__(self):
        self._socket = await websockets.connect(self.url)
        self._task = asyncio.create_task(self._listen())
        return self

    async def __aexit__(self, *_):
        await self._socket.close()
        await self._task

    async def _listen(self):
        async for raw in self._socket:
            frame = decode(raw)
            self.frames.append(frame)
            self.heard(frame)
            if frame.op == "watch":
                self.watched.add((frame.ref, frame.payload["event"]))
            elif frame.op == "read":
                self.read.append(frame.ref)
                asked = self._asked(frame)
                answer = Frame("read", ref=frame.ref, payload=asked, id=frame.id)
                await self._socket.send(encode(answer))
            elif frame.op in ("remove", "remove_item"):
                gone = frame.ref
                if frame.op == "remove_item":
                    gone = (*gone, frame.payload["key"])
                self.tree = {
                    path: node for path, node in self.tree.items() if path[: len(gone)] != gone
                }
            else:
                for depth, (_, kind, props) in enumerate(frame.chain, 1):
                    self.tree.setdefault(frame.ref[:depth], {"_": kind, **props})
                if frame.op == "write":
                    said = frame.payload
                    said = said if isinstance(said, dict) else {"value": said}
                    self.tree[frame.ref].update(said)
                    if frame.chain[-1][1] == "History":
                        self.address = said["uri"]
                        await self._tell(("nav",), "change", value=self.address)
                elif "." in frame.op:
                    self.commands.append({"op": frame.op, "ref": frame.ref, **frame.payload})

    def _asked(self, frame):
        if frame.payload:
            return self.fields.get(frame.payload["field"])
        return self.address if frame.ref == ("nav",) else self.tree[frame.ref]["value"]

    def heard(self, frame):
        """For one that plays more of the browser: each frame as it comes, before the next."""

    async def go(self, address):
        """Go there, as a click on a link does."""
        self.address = address
        await self.says(("nav",), "change", value=address)

    async def says(self, path, event, **fields):
        """Send an event, once somebody listens for it."""
        await until(lambda: (path, event) in self.watched, f"a listener for {event}")
        if event == "change" and path in self.tree:
            self.tree[path]["value"] = fields["value"]
        await self._tell(path, event, **fields)

    async def _tell(self, path, event, **fields):
        # As a browser, which keeps to itself what nobody listens for.
        if (path, event) in self.watched:
            frame = Frame("notify", ref=path, payload={"event": event, **fields})
            await self._socket.send(encode(frame))

    def run_of(self, cell, inside=("pages",)):
        """The path of the node of the Run of ``cell`` in ``inside``, or ``None``."""
        paths = [
            path
            for path, node in self.tree.items()
            if path[:-1] == inside and node.get("cell") == cell
        ]
        assert len(paths) < 2, "two Runs of one cell"
        return paths[0] if paths else None

    def drawn(self, path):
        """What is below ``path``: the values by the last segment."""
        return {
            at[-1]: node.get("value")
            for at, node in self.tree.items()
            if at[: len(path)] == path and at != path
        }
