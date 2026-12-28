"""A space from the command line, in a process of its own."""

from __future__ import annotations

import asyncio
import os
import signal
import socket
import subprocess
import sys

from window import until

import nu
from nuspace.space import stores


__all__ = ["OpenedSpace"]


class OpenedSpace:
    """``nuspace run`` on ``root``, up while the bracket is open. ``specs`` is its ``specs/space.py``."""

    def __init__(self, root, specs=""):
        self.root = root
        root.mkdir(exist_ok=True)
        if specs:
            (root / "specs").mkdir(exist_ok=True)
            (root / "specs" / "space.py").write_text(specs)
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]

    async def __aenter__(self):
        home = self.root / "home"
        home.mkdir(exist_ok=True)
        self.said = self.root / "said.log"
        with self.said.open("w") as said:
            self._process = subprocess.Popen(  # noqa: S603
                [
                    *(sys.executable, "-m", "nuspace._cli", "run", str(self.root)),
                    *("--port", str(self.port), "--no-browser"),
                ],
                env={**os.environ, "HOME": str(home), "NUSPACE_TELEMETRY": "0"},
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
        with socket.socket() as probe:
            return probe.connect_ex(("127.0.0.1", self.port)) == 0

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
        """Run a term as another process does, with stores of its own."""
        return (await nu.arun(nu.With(stores(self.root), body=term)))[0]
