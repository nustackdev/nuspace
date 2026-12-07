"""How local tells the ``.web`` selector where web's tab sessions answer: a file web writes, the entry reads.

A selector entry runs as a plain call where a prog loads, so it cannot read a store,
nor run a term: :class:`AddressFile` reads the file as plain Python. Web
picks a free port when it starts and holds ``host:port`` in
``devices/web/session.addr`` for as long as it runs (``nustd.fs.Hold`` on
local's mount, removed at a clean stop while it is still web's); the
``.web`` entry local hands the kernel reads that file at every load. So no
process holds a port of a web process: a web restarted on another port is
found by the next load. No file (no web started, or it stopped cleanly)
fails that cell, and so does an address nobody answers at (a web that
crashed); the kernel goes on.
"""

from __future__ import annotations

import socket
from pathlib import Path
from typing import TYPE_CHECKING

import nu
from nuspace.web.selectors import selectors as _web_selectors


if TYPE_CHECKING:
    import os

    from nuspace.selector import Entry


__all__ = ["AddressFile", "FreeAddress", "free_address", "web_selectors"]


def free_address(host: str = "127.0.0.1") -> str:
    """``host:port`` with a port nothing listens on now."""
    with socket.socket() as s:
        s.bind((host, 0))
        return f"{host}:{s.getsockname()[1]}"


#: ``FreeAddress(host="127.0.0.1")``: :func:`free_address` as a term, picked each time it runs.
FreeAddress = nu.host(free_address, name="FreeAddress")


class AddressFile:
    """``() -> "host:port"``: the session address web recorded, read from its file at every call.

    A class, so the factory holding it is plain data.

    Args:
        path: The file, absolute.

    Raises:
        ConnectionError: (when called) No file: no web runs on this space.
    """

    __slots__ = ("path",)

    def __init__(self, path: str | os.PathLike[str]) -> None:
        self.path = str(path)

    def __call__(self) -> str:
        """The address in the file, read now."""
        try:
            address = Path(self.path).read_text(encoding="utf-8").strip()
        except FileNotFoundError:
            address = ""
        if not address:
            msg = "No web runs on this space: nothing says where its tabs answer"
            raise ConnectionError(msg)
        return address


def web_selectors(address: str, uploads: str) -> dict[str, Entry]:
    """Web's selector map as local hands it to the kernel: the address read from ``address`` at every load.

    Both paths are absolute, asked of local's mount of the data dir where
    the kernel opens (:data:`~.layout.SESSION_ADDR`,
    :data:`~.layout.UPLOADS_DIR`): the same two web is handed. Carriers run
    on this machine, so the paths hold in every process a prog loads in.

    Args:
        address: The file web holds its address in, absolute.
        uploads: The upload area's dir, absolute.
    """
    return _web_selectors(AddressFile(address), uploads=uploads)
