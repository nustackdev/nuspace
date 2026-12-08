"""local.open: a space's stores without a driver, around a body of ops.

What a script or an agent uses to read and change a space, running or
not. It needs no infra, no kernel and no device, only a space initialized
(``local.init``). It binds every store, Space, State, Web and Conn, so web
ops such as desk edits work through it.

``open`` makes nothing, resets nothing, seeds nothing and takes no lock.
Like every entry point it binds local's mounts of the root and the data
dir, so the checks look through them.
With infra up it publishes to infra's notification server, so a write
lands in the stores and the kernel and web hear it. With none up nobody
listens: it binds the same files publishing nothing, and starts no
server. A plane run asked for through it is started by the live kernel,
or left pending for the next kernel to start.

Like every entry point it yields nothing: what a body wants to keep it
writes into a ref the caller holds (``into=``, ``nu.let``), as in a cell.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
from nu.lang import UNSET, Unset

from ..blocks.meta import resolve_root
from ..blocks.notifier import Answers
from . import binding
from .disk import entered
from .opening import ROOTS


if TYPE_CHECKING:
    from nu.context import Provide
    from nustd.pathlib import PathLikeArg


__all__ = ["open"]


def open(
    path: PathLikeArg,
    *,
    body: nu.Nu,
    blobs: Provide | Unset = UNSET,
) -> nu.Nu:
    """The space at ``path``'s stores bound around ``body``, a body of ops. No driver runs.

    Ops run as in a cell: brackets, ``nuspace.atomic``, named targets, no
    ``Here``. Takes no lock: beside a live kernel and web, or with nothing
    up. Publishes to infra's notification server when it answers as
    this starts, else publishes nothing (nobody listens). Yields nothing:
    the body writes what it keeps into a ref the caller holds.

    Args:
        path: The space's root, a path or a term yielding one. It must be a
            local space, initialized.
        body: What runs with the stores bound.
        blobs: The blob store, as ``local.kernel``. Left out, local's files.

    Raises:
        Missing: No space at ``path`` (at run).
        Refused: A space not initialized, another assembly's, or of an
            older store format (at run).
    """
    blobs = binding.blobs() if blobs is UNSET else blobs
    published = nu.With(binding.stores(ROOTS), blobs, body=body)
    quiet = nu.With(binding.quiet(ROOTS), blobs, body=body)
    chosen = nu.IfDo(Answers(binding.valkey_dir()), published, quiet)
    return entered(resolve_root(path), chosen, any_space=True)
