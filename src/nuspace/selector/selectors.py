"""Selectors: the transforms a node's prog gets by what it is, applied where it loads.

Classes are tags on nodes (``cell.set_classes``): what a cell is. The
selector map says what to do with them, keyed by selector::

    selectors = {
        ".gpu": (on_gpu,),
        ".web": lambda cell, env: (drawn_on(env["web"]),) if "web" in env else (),
    }

An entry is a tuple of :data:`nu.Transform` (``Nu -> Nu``), or a function
of the :class:`~nuspace.cell.CellRef` the prog runs as and the run's env
(``Run.env``, a plain dict) giving one. The function reads its own
namespace of the env; an empty tuple means no wrap, so the same cell runs
headless from ``/.init``, an agent or a test. A bare callable is always
the function, never a lone transform: write ``(on_gpu,)``.

**Order.** Devices contribute their own entries (the web device's ``.web``),
first, innermost; the assembly's go on top, in declared order. Within an
entry, its transforms apply left to right. :func:`ordered` puts every entry
in that order once, and :class:`~.fabric.Selectors` holds the result,
bound in every process a prog loads in (:mod:`.fabric`), so ``load`` finds
them wherever it runs. The kernel gets the full list at start, from
every device type the assembly knows, even one running elsewhere: starting
a device later needs no kernel restart.

The map crosses into carriers inside their context, through cloudpickle, so
an entry may be a class instance, a module level function or a closure.
The transforms an entry gives are used where they are made, never shipped.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import TYPE_CHECKING

import nu

from .fabric import Selectors, SelectorsRef
from .parse import class_of


if TYPE_CHECKING:
    from collections.abc import Iterable

    from nuspace.cell import CellRef


__all__ = ["Entry", "ordered", "selected"]


#: A selector entry: the transforms as they are, or ``(cell, env) -> transforms``.
Entry = Sequence[nu.Transform] | Callable[["CellRef", Mapping[str, object]], Sequence[nu.Transform]]


def _checked(selector: str, entry: object) -> Entry:
    """``entry`` if it is one, raising ``TypeError`` naming ``selector`` otherwise."""
    if callable(entry):
        return entry  # type: ignore[return-value]
    if isinstance(entry, (tuple, list)) and all(callable(t) for t in entry):
        return tuple(entry)
    msg = (
        f"Selector {selector!r}: an entry is a tuple of transforms or a function "
        f"of (cell, env) giving one, got {entry!r}"
    )
    raise TypeError(msg)


def ordered(
    devices: Iterable[Mapping[str, Entry]] = (), own: Mapping[str, Entry] | None = None
) -> tuple[tuple[str, Entry], ...]:
    """Every entry in the order ``load`` applies them: devices' first, then the assembly's.

    Args:
        devices: Each device type's own selector map, as it declares it.
        own: The assembly's, applied on top in declared order.

    Returns:
        ``(class, entry)`` pairs, innermost first.

    Raises:
        ValueError: A selector this version does not take.
        TypeError: An entry that is neither transforms nor a function.
    """
    pairs: list[tuple[str, Entry]] = []
    for held in (*devices, own or {}):
        for selector, entry in held.items():
            pairs.append((class_of(selector), _checked(selector, entry)))
    return tuple(pairs)


def _selected(
    selectors: object, classes: Iterable[str], chain: Iterable[str], env: object
) -> list[nu.Transform]:
    if not isinstance(selectors, Selectors):
        return []
    from nuspace.cell import CellRef

    ids = list(chain)
    cell = CellRef.of_entry(ids[-2] if len(ids) > 1 else "", ids[-1])
    held = dict(env) if isinstance(env, Mapping) else {}
    return list(selectors.matching(list(classes or []), cell, held))


#: Asks the entries for their transforms: host, as nu cannot call Python functions itself.
_Selected = nu.host(_selected, name="Selected")


def selected(classes: nu.ListArg, chain: nu.ListArg, env: nu.Nu) -> nu.Nu:
    """The transforms the selectors bound here give a node with ``classes``, first innermost.

    None bound, an empty list. A function that raises fails the body
    loading the node.

    Args:
        classes: The node's classes.
        chain: The chain it runs as, root first.
        env: The run's env, a dict.

    Yields:
        A list of :data:`nu.Transform`, for ``MNu.transform``.
    """
    return _Selected(SelectorsRef(), classes, chain, env)
