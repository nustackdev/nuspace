"""The kernel's own nu interactions. The driver and the body are composed of these and the ops.

- :class:`RulesRef`, :class:`Ruled`: the rules bound, and a loaded program through them.
- :class:`Merged`: an env with a parent's override on top.
- :class:`Item`, :class:`ItemPart`, :class:`KeyBelow`: reconcile keys and exec keys.
- :class:`Joined`, :class:`Parts`, :class:`Under`: a chain as one key and back, a chain's prefix.
- :class:`LostText`: why a placement lost its cell.
- :class:`Captured`: a bracket capturing a body's output, in the worker.
- :class:`HasOut`, :class:`TakeOut`: the output not written yet.
- :class:`ErrorText`: a caught error as text.

"""

from __future__ import annotations

import contextlib
import traceback
from contextlib import asynccontextmanager, contextmanager
from typing import TYPE_CHECKING

from nu.context import FabricRef
from nu.engine.structure import Declared
from nu.lang import Bracket, ScalarAction, ScalarQuery, is_null

from . import out as _out
from .rules import Rules


if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable, Iterator

    import nu
    from nu.lang.runtime import Context, Runtime


__all__ = [
    "Captured",
    "ErrorText",
    "HasOut",
    "Item",
    "ItemPart",
    "Joined",
    "KeyBelow",
    "LostText",
    "Merged",
    "Parts",
    "Ruled",
    "RulesRef",
    "RunOutRef",
    "TakeOut",
    "Under",
]


class RulesRef(FabricRef):
    """The :class:`~.rules.Rules` bound on the context. NULL when none is."""

    fabric = Rules


class RunOutRef(FabricRef):
    """The :class:`~.out.RunOut` bound on the context. NULL outside a run."""

    fabric = _out.RunOut


def _value(v: object, default: object) -> object:
    return default if v is None or is_null(v) else v


class _Pure(ScalarQuery):
    """A query computed from its children's values by :meth:`_apply`."""

    def _apply(self, *values: object) -> object:
        raise NotImplementedError

    def _compile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        def thunk(rt: Runtime) -> object:
            return self._apply(*(c(rt) for c in children))

        return thunk

    def _acompile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        async def athunk(rt: Runtime) -> object:
            return self._apply(*[await c(rt) for c in children])

        return athunk


class Item(_Pure):
    """A reconcile key for one child: ``"<id>|<prog_version>|<restart token>"``. Hashable, so arms key by it."""

    def __init__(self, child: object, version: object, token: object) -> None:
        super().__init__(child, version, token)

    def _apply(self, child: object, version: object, token: object) -> object:
        return f"{child}|{int(_value(version, 0))}|{_value(token, '')}"


class ItemPart(_Pure):
    """One part of an :class:`Item`: 0 the child's id, 1 its version (an int), 2 its token."""

    def __init__(self, item: object, part: int) -> None:
        super().__init__(item, part)

    def _apply(self, item: object, part: object) -> object:
        value = str(item).split("|")[int(part)]  # type: ignore[call-overload]
        return int(value) if part == 1 else value


class KeyBelow(_Pure):
    """An exec's key: the ids of ``chain`` below the run's cell, then ``child``, joined by ``/``.

    Args:
        chain: The chain of the cell whose child it is (``Here.cell``).
        depth: The length of the run's own chain.
        child: The child's id.
    """

    def __init__(self, chain: object, depth: object, child: object) -> None:
        super().__init__(chain, depth, child)

    def _apply(self, chain: object, depth: object, child: object) -> object:
        below = [*list(chain)[int(depth) :], str(child)]  # type: ignore[call-overload]
        return "/".join(below)


class LostText(_Pure):
    """Why a placement lost its cell, as text: ``Worker exited: <code>`` for a process gone, else the error."""

    def __init__(self, error: object) -> None:
        super().__init__(error)

    def _apply(self, error: object) -> object:
        from nustd.pool import CarrierGone

        exc = getattr(error, "exception", None)
        if isinstance(exc, CarrierGone):
            return f"Worker exited: {exc.exitcode}"
        if exc is None:
            return str(_value(error, ""))
        text = str(exc)
        return f"{type(exc).__name__}: {text}" if text else type(exc).__name__


class Ruled(_Pure):
    """A loaded program through the rules matching its node's classes, first innermost.

    Runs where the prog loads, on the rules bound there; none bound, the
    program as it came. A rule that raises fails the body loading it.

    Args:
        rules: :class:`RulesRef`.
        program: The loaded program, a term.
        classes: The node's classes.
        chain: The chain it runs as, root first.
        env: The run's env, a dict.
    """

    def __init__(
        self, rules: object, program: object, classes: object, chain: object, env: object
    ) -> None:
        super().__init__(rules, program, classes, chain, env)

    def _apply(
        self, rules: object, program: object, classes: object, chain: object, env: object
    ) -> object:
        if not isinstance(rules, Rules):
            return program
        from nuspace.places import Cell  # places imports the ops, which import the kernel

        held = _value(env, {})
        return rules.apply(
            program,  # type: ignore[arg-type]
            Cell(tuple(chain)),  # type: ignore[arg-type]
            dict(held) if isinstance(held, dict) else {},
            list(_value(classes, [])),  # type: ignore[call-overload]
        )


class Merged(_Pure):
    """``env`` with ``override``'s namespaces on top: what a parent hands its children."""

    def __init__(self, env: object, override: object) -> None:
        super().__init__(env, override)

    def _apply(self, env: object, override: object) -> object:
        base, top = _value(env, {}), _value(override, {})
        return {**dict(base), **dict(top)}  # type: ignore[call-overload]


class Joined(_Pure):
    """A chain as one key, its ids joined by ``/``: what a run's host restarts on."""

    def __init__(self, chain: object) -> None:
        super().__init__(chain)

    def _apply(self, chain: object) -> object:
        return "/".join(_value(chain, []))  # type: ignore[call-overload]


class Under(_Pure):
    """Whether ``chain`` starts with ``prefix``: an exec recorded under a run's chain as it stands."""

    def __init__(self, chain: object, prefix: object) -> None:
        super().__init__(chain, prefix)

    def _apply(self, chain: object, prefix: object) -> object:
        held, top = list(_value(chain, [])), list(_value(prefix, []))  # type: ignore[call-overload]
        return held[: len(top)] == top


class Parts(_Pure):
    """A :class:`Joined` key back as the chain, a list of ids."""

    def __init__(self, key: object) -> None:
        super().__init__(key)

    def _apply(self, key: object) -> object:
        return str(key).split("/")


class Captured(Bracket):
    """Capture the body's output into a fresh :class:`~.out.RunOut`, bound on the context.

    A bracket for ``nu.With``. Only meaningful on a loop: the contextvar
    follows tasks, and a sync body offloaded to a thread follows only if the
    thread copied the context (nu's own pool does).
    """

    @contextmanager
    def _open(self, ctx: Context) -> Iterator[Context]:
        """Sync form: bind the buffer, attribute nothing."""
        yield ctx.bind(_out.RunOut, _out.RunOut())

    @asynccontextmanager
    async def _aopen(self, ctx: Context) -> AsyncIterator[Context]:
        """Tee the process, point the contextvar at a fresh buffer, bind it."""
        _out.install()
        held = _out.RunOut()
        token = _out.current.set(held)
        try:
            yield ctx.bind(_out.RunOut, held)
        finally:
            with contextlib.suppress(ValueError):
                _out.current.reset(token)


class HasOut(_Pure):
    """Whether the run or exec has whole lines not written yet. False outside one."""

    def __init__(self) -> None:
        super().__init__(RunOutRef())

    def _apply(self, held: object) -> object:
        return isinstance(held, _out.RunOut) and held.pending


class TakeOut(ScalarAction):
    """The output not written yet, what ``Run.out`` or ``Exec.out`` is extended with.

    Marks it taken.

    Args:
        extra: Text appended first as one stderr entry, eg a traceback.
            NULL or "" appends nothing.
        final: Take unfinished lines too. A config child.

    Yields:
        A list of ``[ts, stream, text]``, ``[]`` outside a run.
    """

    _mutates = Declared(value=frozenset({0}), name="mutates")

    def __init__(self, extra: object = "", *, final: nu.BoolArg = False) -> None:
        super().__init__(RunOutRef(), extra, final)

    @staticmethod
    def _take(held: object, extra: object, final: object) -> list:
        if not isinstance(held, _out.RunOut):
            return []
        extra = _value(extra, "")
        if extra:
            held.note(_out.STDERR, str(extra))
        return held.take(final=bool(final))

    def _compile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        def thunk(rt: Runtime) -> object:
            return self._take(*(c(rt) for c in children))

        return thunk

    def _acompile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        async def athunk(rt: Runtime) -> object:
            return self._take(*[await c(rt) for c in children])

        return athunk


class ErrorText(_Pure):
    """A caught error as text: ``Type: message``, or its whole traceback.

    Args:
        error: What ``TryCatch`` bound, a ``CaughtError``.
        full: The traceback rather than the one line. A config child.
    """

    def __init__(self, error: object, *, full: nu.BoolArg = False) -> None:
        super().__init__(error, full)

    def _apply(self, error: object, full: object) -> object:
        exc = getattr(error, "exception", None)
        if exc is None:
            return str(_value(error, ""))
        if full:
            return "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
        text = str(exc)
        return f"{type(exc).__name__}: {text}" if text else type(exc).__name__
