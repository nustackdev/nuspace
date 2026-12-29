"""What the commands share: the console, the versions, which space, and how it is held open.

Which space, the way ``git`` finds a repository: PATH when given, else the
nearest space at or above the current directory, else the home space (root
``~``, data in ``~/.nuspace``). Finding one is plain Python, the command line
being a host program.
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import signal
import stat
import sys
from collections.abc import Callable
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any, TypeVar

import rich_click as click
from rich.console import Console

import nu
from nuspace._branding import header
from nuspace.std.spaces.local import SpaceRefused
from nuspace.std.spaces.local.layout import DATA_DIR, META_FILE, OLD, STORE_FILE
from nustd.fs import FsLocked


__all__ = [
    "announce",
    "console",
    "hold",
    "path_argument",
    "space_root",
    "tilde",
    "version_of",
]


console = Console()

_F = TypeVar("_F", bound=Callable[..., Any])


def version_of(package: str) -> str:
    """The installed version of ``package``, or a dev marker when it is not installed."""
    try:
        return version(package)
    except PackageNotFoundError:
        return "0.0.0+dev"


def path_argument(fn: _F) -> _F:
    """The space's root a command takes, positional and optional: see :func:`space_root`."""
    return click.argument("path", required=False)(fn)


def space_root(path: str | None) -> Path:
    """The root of the space a command means, absolute.

    PATH when given, else the nearest space at or above the current
    directory, else home.
    """
    if path is not None:
        return Path(path).expanduser().resolve()
    return nearest_space(Path.cwd().resolve()) or Path.home()


def nearest_space(start: Path) -> Path | None:
    """The nearest space at or above ``start``."""
    return next((root for root in (start, *start.parents) if is_space(root)), None)


def is_space(root: Path) -> bool:
    """Whether there is a space at ``root``, an old one too. Settings of the user alone make none."""
    return any((root / name).exists() for name in (META_FILE, STORE_FILE, *OLD))


def tilde(path: str | Path) -> str:
    """``path`` as a person reads it: absolute, home as ``~``."""
    root = Path(path).expanduser().resolve()
    try:
        return str(Path("~") / root.relative_to(Path.home().resolve()))
    except ValueError:
        return str(root)


def announce(root: Path) -> None:
    """Say which space this is. The web server prints the URL and how to stop once it is up."""
    where = f"Path: {tilde(root / DATA_DIR)}"
    console.print(
        header("sm", version=version_of("nuspace"), where=where), highlight=False, soft_wrap=True
    )


def hold(term: nu.Nu) -> None:
    """Run a space until stopped, then let the brackets close it.

    Ctrl+C, SIGTERM and SIGHUP (its terminal closed) stop it alike: the
    first starts the close, the second only says it is under way, a third
    leaves at once, status 130. A signal ignored when the command started (a
    run in the background, ``nohup``) stays ignored. A file, directory or port
    the space cannot use (any :class:`OSError`, its path and reason kept) is a
    short error, and so is a space that is refused; any other error is ours
    and keeps its traceback.
    """
    try:
        asyncio.run(_held(term))
    except (KeyboardInterrupt, asyncio.CancelledError):
        console.print("[dim]Stopped[/dim]")
    except FsLocked as e:
        by = " on {host}, pid {pid}".format_map(e.holder) if e.holder else ""
        raise click.ClickException(f"This space is open already{by}.") from None
    except SpaceRefused as e:
        raise click.ClickException(str(e)) from None
    except OSError as e:  # the host's: a path it cannot use, a port taken, a full disk
        raise click.ClickException(str(e) or type(e).__name__) from None


#: The signals that stop a held run, as Ctrl+C does.
STOPS = tuple(
    getattr(signal, name) for name in ("SIGINT", "SIGTERM", "SIGHUP") if hasattr(signal, name)
)


async def _held(term: nu.Nu) -> None:
    """``term`` run on this loop, each stop signal counted by :class:`_Stops` while it runs."""
    stops = _Stops(asyncio.current_task(), asyncio.get_running_loop())
    with stops:
        await nu.arun(term)


class _Stops:
    """The stop signals, while a held run evaluates: the first cancels it, the second says so, the third forces.

    Forcing is leaving at once, exit status 130, whatever the close was
    doing: the workers end with their parent. One terminal closing can send its SIGHUP more than once
    (the shell's relay, then the kernel's), so SIGHUP counts once.

    Plain handlers, not the loop's: they count and force even while the loop
    is blocked in a sync call, and hand the loop only its own work, the
    cancel and the note. Blocked in a call that takes no signal, nothing runs.
    """

    def __init__(self, task: asyncio.Task | None, loop: asyncio.AbstractEventLoop | None) -> None:
        self.task = task
        self.loop = loop
        self.count = 0
        self.hung_up = False
        self.taken: dict[int, object] = {}

    def __enter__(self) -> _Stops:
        for sig in STOPS:
            before = signal.getsignal(sig)
            if before is signal.SIG_IGN:
                continue  # started in the background, or under nohup: not ours to take
            try:
                signal.signal(sig, self.stop)
            except ValueError:  # not the main thread: no handler can be set
                continue
            self.taken[sig] = before
        return self

    def __exit__(self, *exc: object) -> None:
        for sig, before in self.taken.items():
            with contextlib.suppress(TypeError):  # one not set from Python cannot be put back
                signal.signal(sig, before)  # type: ignore[arg-type]

    def stop(self, sig: int, _frame: object = None) -> None:
        """One stop signal: cancel, then say the close is under way, then force."""
        if sig == getattr(signal, "SIGHUP", None):
            if self.hung_up:
                return
            self.hung_up = True
            with contextlib.suppress(
                OSError
            ):  # in a signal handler: never raise into the main thread
                _hung_up()
        self.count += 1
        if self.count == 1:
            self.loop.call_soon_threadsafe(self.task.cancel)  # type: ignore[union-attr]
            return
        if self.count == 2:
            note = "[dim]Stopping, closing what runs. Ctrl+C again to force[/dim]"
            self.loop.call_soon_threadsafe(console.print, note)  # type: ignore[union-attr]
            return
        _forced()


def _forced() -> None:
    """Out at once, status 130: no close, no wait for what is still unwinding."""
    for stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            stream.flush()
    os._exit(130)


def _hung_up() -> None:
    """The terminal closed: this process's stdout and stderr, where they were that terminal, go to the null device.

    Writing to a terminal that hung up fails, so the close would fail on its
    first line. A stream redirected to a file is left alone: it still takes
    what the close says.
    """
    null = os.open(os.devnull, os.O_WRONLY)
    for fd in (1, 2):
        try:
            # A terminal is a character device; a hung up one may no longer say it is a tty.
            gone = stat.S_ISCHR(os.fstat(fd).st_mode)
        except OSError:
            gone = True  # nor say anything at all, once its session leader left (macOS)
        if gone:
            os.dup2(null, fd)
    if null > 2:  # not one of the two itself, which a closed one hands out
        os.close(null)
