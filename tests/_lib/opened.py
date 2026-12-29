"""A space from the command line, in a process of its own."""

from __future__ import annotations

import asyncio
import os
import signal
import subprocess
import sys
from pathlib import Path

from window import free_port, until

import nu
from nuspace.std.spaces import local


__all__ = ["OpenedSpace"]


class OpenedSpace:
    """``nuspace run`` on ``root``, up while the bracket is open. ``specs`` is its ``specs/space.py``.

    It has the package ``testing`` too, as the tests have.
    """

    def __init__(self, root, specs=""):
        self.root = root
        root.mkdir(exist_ok=True)
        if specs:
            (root / "specs").mkdir(exist_ok=True)
            (root / "specs" / "space.py").write_text(specs)
        self.port = free_port()

    async def __aenter__(self):
        home = self.root / "home"
        home.mkdir(exist_ok=True)
        self.said = self.root / "said.log"
        path = os.pathsep.join(
            filter(None, [str(Path(__file__).parent), os.environ.get("PYTHONPATH")])
        )
        with self.said.open("w") as said:
            self._process = subprocess.Popen(  # noqa: S603
                [
                    *(sys.executable, "-m", "nuspace._cli", "run", str(self.root)),
                    *("--port", str(self.port), "--no-browser"),
                ],
                env={**os.environ, "HOME": str(home), "NUSPACE_TELEMETRY": "0", "PYTHONPATH": path},
                stdin=subprocess.DEVNULL,
                stdout=said,
                stderr=subprocess.STDOUT,
            )
        try:
            await until(self._is_up, "the server")
        except BaseException:
            await self.__aexit__()
            raise
        return self

    def _is_up(self):
        assert self._process.poll() is None, self.said.read_text()
        return "running at" in self.said.read_text()

    async def __aexit__(self, *_):
        self._process.send_signal(signal.SIGTERM)
        try:
            await asyncio.to_thread(self._process.wait, 15)
        finally:
            self._process.kill()

    @property
    def pid(self):
        return self._process.pid

    async def run(self, term):
        """Run a term as another process does."""
        return (await nu.arun(local.open(self.root, body=term)))[0]
