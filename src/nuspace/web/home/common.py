"""What Home's cells share, settings too: the stores, the space's name, the versions.

The stores they read, the space's name and path, the
versions this process runs, and the shaping helpers. Reads are bare nu terms, bracketed by the caller. Shaping is plain Python
over plain data, run as a host call once the read is done: it never reads a
store. Workers import this module: nothing here may pull in a server.
"""

from __future__ import annotations

import importlib.metadata
from pathlib import Path

import nu
import nustd.ui
from nuspace.shapes import Space
from nuspace.shapes.node import UNTITLED
from nuspace.utils.tree import entry, parent_of


__all__ = [
    "HISTORY",
    "LIVE",
    "VERSIONS",
    "Compact",
    "Head",
    "SpaceName",
    "SpaceWhere",
    "compact",
    "ids",
    "plane_of",
    "title",
    "version",
]


#: Every run ever, by node: ``HISTORY[node].ids``. Read one node's list at a time.
HISTORY = Space.run_indexes.history

#: What runs now: every run asked for and not ended, by id.
LIVE = Space.run_indexes.live


def ids(held: nu.Nu) -> nu.List:
    """The keys of a dict ref, ``[]`` when it was never made. O(its keys)."""
    return nu.List(nu.If(held.exists(), nu.list(held.keys()), []))


def title(plane: nu.StrArg) -> nu.Str:
    """A plane's title: its name (its canonical entry's), else ``Untitled``. O(depth)."""
    name = entry(parent_of(plane), plane).name.fallback("")
    return nu.Str(nu.If(name == "", UNTITLED, name))


def plane_of(run: nu.StrArg) -> nu.Str:
    """The node a run runs: the last id of its chain, ``""`` for no run. 1 read."""
    chain = nu.List(Space.runs[run].cell.fallback([]))
    return nu.Str(nu.If(chain.len() > 0, chain[-1], ""))


def compact(n: object) -> str:
    """A count as Home writes it: full digits to 9,999, compact past (``18.4K``, ``1.2M``)."""
    value = int(n or 0)
    if value < 10_000:
        return f"{value:,}"
    for size, unit in ((1_000_000_000, "B"), (1_000_000, "M"), (1_000, "K")):
        if value >= size:
            shown = f"{value / size:.1f}".removesuffix(".0")
            return f"{shown}{unit}"
    return f"{value:,}"  # pragma: no cover


#: ``Compact(n)``: :func:`compact` as a term.
Compact = nu.host(compact, name="HomeCompact")


def version(dist: str) -> str:
    """An installed distribution's version, ``""`` when it is not installed."""
    try:
        return importlib.metadata.version(dist)
    except importlib.metadata.PackageNotFoundError:
        return ""


#: ``{label: version}`` of what this process runs, read once as the module is imported:
#: a running term does not ask importlib. nu ships as the ``nucore`` distribution.
VERSIONS = {"nuspace": version("nuspace"), "nu": version("nucore")}


def _name(path: object) -> str:
    text = str(path or "").rstrip("/")
    return text.rpartition("/")[2] if text else "Throwaway store"


def _where(path: object) -> str:
    text = str(path or "")
    home = str(Path.home())
    return "~" + text[len(home) :] if text == home or text.startswith(home + "/") else text


#: ``SpaceName(path)``: the space's name, its directory's base name.
SpaceName = nu.host(_name, name="HomeSpaceName")

#: ``SpaceWhere(path)``: the path with the home directory as ``~``.
SpaceWhere = nu.host(_where, name="HomeSpaceWhere")


class Head(nustd.ui.Row):
    """A subsection's head, under a section's title: its own title, and how many it shows."""

    title = nustd.ui.HeadingRef.slot(level=3)
    count = nustd.ui.TextRef.slot(size="sm", tone="muted")
