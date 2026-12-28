"""``nuspace run``: a space, open in the browser until it is stopped.

``--port`` binds that one and a taken one is a short error, checked before
anything starts. Without it, the first free port from 8080 up.
"""

from __future__ import annotations

import errno
import socket

import rich_click as click

from nuspace._cli._meta import announce, hold, path_argument, space_root
from nuspace.space import OldSpace, open_space


__all__ = ["run"]


#: Where the search for a free port starts when none is given, and how far it goes.
DEFAULT_PORT = 8080
_SCAN = 100


def _bindable(host: str, port: int) -> bool:
    """Whether the server could bind ``host:port`` now, probed as uvicorn binds it."""
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM, flags=socket.AI_PASSIVE)
    except socket.gaierror as e:
        raise click.ClickException(f"Cannot bind {host}: {e.strerror}.") from None
    family, kind, proto, _, address = infos[0]
    with socket.socket(family, kind, proto) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(address)
        except OSError as e:
            if e.errno in (errno.EADDRINUSE, errno.EACCES):
                return False
            raise click.ClickException(f"Cannot bind {host}:{port}: {e.strerror}.") from None
    return True


def _port(host: str, port: int | None) -> int:
    """The port to serve on: ``port`` if free, else a short error; None, the first free from 8080."""
    if port is not None:
        if not _bindable(host, port):
            raise click.ClickException(
                f"Port {port} on {host} is taken. Pick another with -p, or drop -p for a free one."
            )
        return port
    for candidate in range(DEFAULT_PORT, DEFAULT_PORT + _SCAN):
        if _bindable(host, candidate):
            return candidate
    raise click.ClickException(
        f"No free port on {host} in {DEFAULT_PORT}-{DEFAULT_PORT + _SCAN - 1}. Pick one with -p."
    )


@click.command(
    short_help="Open a space.",
    help=(
        "Open the space at PATH in the browser, and keep it going until Ctrl+C. It is made"
        " if missing. Without PATH, the nearest space up from here, else the home space at ~."
    ),
)
@path_argument
@click.option("--host", default="127.0.0.1", show_default=True, help="Interface to serve on.")
@click.option(
    "-p",
    "--port",
    type=int,
    help="Port to serve on, an error if taken. Default: the first free one from 8080.",
)
@click.option("--no-browser", is_flag=True, help="Do not open the browser.")
def run(path: str | None, host: str, port: int | None, no_browser: bool) -> None:
    """Run until Ctrl+C."""
    root = space_root(path)
    try:
        space = open_space(root, host=host, port=_port(host, port), open_browser=not no_browser)
    except (OldSpace, OSError) as e:
        raise click.ClickException(str(e)) from None
    announce(root)
    hold(space)
