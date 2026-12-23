"""What the commands share: the console, the versions, which space, its assembly, and how it is held open.

Which space, the way ``git`` finds a repository: PATH when given, else the
nearest space at or above the current directory, else the home space (root
``~``, data in ``~/.nuspace``). ``--tmp`` is a throwaway one instead.

Which assembly runs it: the one its ``meta.json`` names, imported as
``nuspace.space.<name>``. A space without one yet, new, throwaway or made
before ``meta.json``, is :data:`DEFAULT_ASSEMBLY`'s. The command line reads
``meta.json`` the way the assemblies do, one small term over a read only
mount of its own (:func:`space_meta`). The commands call only the
assembly's entry points, so the command line is the same over any assembly.

Finding a space is plain Python, the command line being a host program:
argv to a root, the nearest one up from here looked for file by file.

How it is held: one term, one run (:func:`hold`). What the CLI needs back,
run's exit status, an entry point writes into a ref the CLI hands
it (:data:`EXIT`), bound to a dict the CLI reads once the run is over.
"""

from __future__ import annotations

import asyncio
import contextlib
import importlib
import os
import signal
import stat
import sys
from collections.abc import Callable
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import TYPE_CHECKING, Any, TypeVar

import rich_click as click
from rich.console import Console
from rich.text import Text

import nu
import nustd.fs
from nuspace import _telemetry
from nuspace._branding import BLUE, header
from nuspace.errors import Refused
from nuspace.space.blocks.meta import DATA_DIR, META_FILE, meta_in
from nuspace.space.blocks.notifier import NotifierGone
from nuspace.space.local.layout import MADE_BEFORE


if TYPE_CHECKING:
    from types import ModuleType

    from nuspace.space.blocks.meta import Meta


__all__ = [
    "DEFAULT_ASSEMBLY",
    "EXIT",
    "Out",
    "announce",
    "assembly",
    "console",
    "hold",
    "initialized",
    "nearest_space",
    "path_argument",
    "space_meta",
    "space_root",
    "tilde",
    "tmp_option",
    "version_of",
]


console = Console()

#: The assembly of a space whose ``meta.json`` names none yet.
DEFAULT_ASSEMBLY = "local"

#: What a module needs to be an assembly the commands can call.
_ENTRY_POINTS = ("run", "infra", "kernel", "web", "open", "init")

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


def tmp_option(fn: _F) -> _F:
    """``--tmp``: a throwaway space instead of one found, for the commands that run one."""
    return click.option(
        "--tmp",
        is_flag=True,
        help="A throwaway space in a temp dir, initialized, gone at close. Not with one component alone.",
    )(fn)


def space_root(path: str | None, *, tmp: bool = False) -> str | None:
    """The root of the space a command means, absolute. None with ``tmp``, a throwaway.

    PATH when given, else the nearest space at or above the current
    directory (:func:`nearest_space`), else home.
    """
    if tmp:
        if path is not None:
            raise click.UsageError("Give PATH or --tmp, not both.")
        return None
    if path is not None:
        return str(Path(path).expanduser().resolve())
    return str(nearest_space(Path.cwd()) or Path.home())


def _is_space(root: Path) -> bool:
    """Whether ``root`` holds a space: ``meta.json`` in its data dir, or a store made before it."""
    data = root / DATA_DIR
    return (data / META_FILE).is_file() or (data / MADE_BEFORE).is_file()


def nearest_space(start: str | Path) -> Path | None:
    """The nearest space at or above ``start``, one made before ``meta.json`` too. None when there is none."""
    here = Path(start).expanduser().resolve()
    return next((d for d in (here, *here.parents) if _is_space(d)), None)


#: The tag the command line mounts a space's root under, read only, to read its ``meta.json``.
MOUNT = nustd.fs.FsRef("nuspace.cli")


def space_meta(root: str) -> Meta | None:
    """``meta.json`` of the space at ``root``, or None when there is none: a small term run here.

    The root mounted read only, nothing made, the meta read as every
    assembly reads it. A root not there yet is no space.

    Raises:
        click.ClickException: The file is there but does not read as a meta.
    """
    read = meta_in(MOUNT / f"{DATA_DIR}/{META_FILE}")
    term = nustd.fs.mount(root, tag=MOUNT, readonly=True, create=False, follow="any", body=read)
    try:
        return nu.run(term)[0]
    except (FileNotFoundError, NotADirectoryError):
        return None
    except Refused as e:
        raise click.ClickException(str(e)) from None


def assembly(root: str | None) -> ModuleType:
    """The assembly of the space at ``root``: the one its ``meta.json`` names, else the default.

    None, a throwaway root, is the default's. A name that does not import
    as ``nuspace.space.<name>``, or imports as something without the entry
    points, is a short error, as is a ``meta.json`` that does not read.
    """
    name = DEFAULT_ASSEMBLY
    if root is not None:
        meta = space_meta(root)
        if meta is not None:
            name = meta.assembly
    module = None
    if name.isidentifier():
        try:
            module = importlib.import_module(f"nuspace.space.{name}")
        except ImportError as e:
            msg = f"This space's assembly {name!r} does not import: {e}."
            raise click.ClickException(msg) from None
    if module is None or not all(hasattr(module, n) for n in _ENTRY_POINTS):
        msg = f"This space's meta.json names {name!r}, which is no assembly of nuspace.space."
        raise click.ClickException(msg)
    return module


def tilde(path: str | Path) -> str:
    """``path`` as a person reads it: absolute, home as ``~``."""
    root = Path(path).expanduser().resolve()
    try:
        return str(Path("~") / root.relative_to(Path.home().resolve()))
    except ValueError:
        return str(root)


def announce(path: str | None, *, alone: str | None = None, plane: str | None = None) -> None:
    """Say which space this is, and how to stop it when no server line will.

    Served, the web server prints the URL and how to stop once it is up, so
    the header leaves both to it. ``alone`` says what runs without web,
    eg ``headless``. ``path`` None is a throwaway space.
    """
    console.print(
        header(
            "sm",
            version=version_of("nuspace"),
            where="throwaway space, gone at close"
            if path is None
            else f"Path: {tilde(Path(path) / DATA_DIR)}",
        ),
        highlight=False,
        soft_wrap=True,
    )
    if plane is not None:
        console.print(
            Text.assemble(("plane ", "dim"), (plane, BLUE)), highlight=False, soft_wrap=True
        )
    if alone is not None:
        console.print(f"[dim]{alone}, Ctrl+C to stop[/dim]")


def initialized(root: str) -> bool:
    """Whether the space at ``root`` says its assembly's init ran: ``"init": true`` in its meta.json."""
    meta = space_meta(root)
    return meta is not None and meta.init


class Out(nu.Shape):
    """What a held run hands back to the CLI, in a dict the CLI binds and reads after.

    Attributes:
        code: Run's exit status, from an entry point that records it
            (``run(..., into=EXIT)``): the kernel's own when it ends, 2 for
            a refusal, 1 when web gave up. 0 when nothing wrote it.
    """

    code = nu.IntRef.slot()


#: The ref an entry point writes run's exit status into.
EXIT = Out.code


def hold(term: nu.Nu) -> int:
    """Run a space until stopped, then let the brackets close it. The exit status.

    Ctrl+C, SIGTERM and SIGHUP (its terminal closed) stop it alike: the
    first starts the close, the second only says it is under way, a third
    leaves at once, status 130, leaving what the close had not ended for the
    next kernel's reap. A signal ignored when the command started (a run in
    the background, ``nohup``) stays ignored. Closing unwinds the term's
    brackets from the inside out: the drivers
    end what is live (in their workers under ``run``), the pool stops its
    workers, then the stores, the notification server and the locks close.
    A run
    refused (a kernel of the space runs elsewhere, an older store format)
    is a short error, and so is a file, directory or port the space
    cannot use (any :class:`OSError`, its path and reason kept); any other
    error is ours and keeps its traceback. What is still queued for telemetry (see
    :mod:`nuspace._telemetry`) gets a short grace to go at the end.

    The term runs with :class:`Out` bound, so whatever it writes to
    :data:`EXIT` is read back: 0 when nothing did, or at a stop here.

    Compiled and evaluated without law validation: the space program is ours
    and tested, and validating its whole tree costs seconds per start.
    Its forms are stripped first (``nu.tree.strip_forms``), which only the
    skipped validation would need: a fifth of the nodes, the drivers'
    terms shipped to the workers included, and web is up about 0.6s sooner.
    """
    out: dict[str, object] = {}
    program = nu.compile(nu.tree.strip_forms(term))
    try:
        asyncio.run(_held(program, nu.Context().bind(dict, out, Out)))
    except (KeyboardInterrupt, asyncio.CancelledError):
        console.print("[dim]Stopped[/dim]")
        return 0
    except (Refused, NotifierGone) as e:
        raise click.ClickException(str(e)) from None
    except OSError as e:  # the host's: a path it cannot use, a port taken, a full disk
        raise click.ClickException(str(e) or type(e).__name__) from None
    finally:
        _telemetry.flush()
    return int(out.get("code", 0))


#: The signals that stop a held run, as Ctrl+C does.
STOPS = tuple(
    getattr(signal, name) for name in ("SIGINT", "SIGTERM", "SIGHUP") if hasattr(signal, name)
)


async def _held(program: nu.Program, ctx: nu.Context) -> None:
    """``program`` evaluated on this loop, each stop signal counted by :class:`_Stops` while it runs."""
    stops = _Stops(asyncio.current_task(), asyncio.get_running_loop())
    with stops:
        await nu.aeval(program, ctx)


class _Stops:
    """The stop signals, while a held run evaluates: the first cancels it, the second says so, the third forces.

    Forcing is leaving at once, exit status 130, whatever the close was
    doing: the next kernel's reap ends what it had not, the workers end with
    their parent. One terminal closing can send its SIGHUP more than once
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
    what the close says. The workers' writes fail where they print and their
    close goes on; their logs keep what they say.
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
