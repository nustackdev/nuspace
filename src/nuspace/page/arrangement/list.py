"""``List``: Blocks one below the other, in the order they have in the space."""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

import nu
import nustd.itertools as it
import nustd.kv as kv
from nucell.cell import Cell, Cells
from nuspace.page.blocks import blocks, is_block
from nuspace.page.failing import kept, logged
from nuspace.page.viewport import Follow

from .base import Arrangement
from .changes import send
from .ref import END, LIST, START
from .window import Window, anchor, loaded, loading, most, newest, oldest


if TYPE_CHECKING:
    from nuspace.page.executors import Executor
    from nuspace.page.refs import PageRunRef


__all__ = ["List"]


class List(Arrangement):
    """The Blocks in the order nucell keeps. So moving one here moves it in the sidebar, and the other way round.

    With ``lazy`` only some are loaded, for a Page with very many::

        from nuspace.page import Page, arrangement, executors, viewport

        class Log(Page, arrangement.List, viewport.Follow):
            lazy = True
            executor = executors.web.lazy_list()

    It begins with ``window`` of them: the last ones with :class:`~nuspace.page.viewport.Follow` in
    the line, and else the first. ``page`` more come as the view gets near what isn't loaded.
    With that executor only what is loaded runs, and else all do.

    One can also open somewhere else, and then more come at both ends::

        import nu
        import nustd.kv as kv
        from nucell_std.state import state
        from nuspace.page import Page, arrangement

        class Read(nu.Shape):
            last = kv.StrRef.slot()

        class Book(Page, arrangement.List):
            lazy = True

            @classmethod
            def opens_at(cls):
                return kv.atomic(state(Read).last.fallback(""))
    """

    kind: ClassVar[str] = LIST

    #: Whether only some of the Blocks are loaded. No other shows, also when all of them run.
    lazy: ClassVar[bool] = False
    #: How many it begins with.
    window: ClassVar[int] = 60
    #: How many more come each time.
    page: ClassVar[int] = 20
    #: The first Block is the newest, as in a feed: whoever adds one puts it first. What comes
    #: there pushes no other out of what is loaded. Not with ``Follow``, which keeps the end in view.
    newest_first: ClassVar[bool] = False

    @classmethod
    def starts_newest(cls) -> bool:
        """Whether it begins at its end, as one does that follows it."""
        return issubclass(cls, Follow)

    @classmethod
    def check(cls, executor: Executor) -> None:
        """Refuse what can't be together."""
        if cls.newest_first and cls.starts_newest():
            msg = f"{cls.__name__}: newest_first has the start in view and Follow the end, so pick one"
            raise TypeError(msg)
        if executor.windowed and not cls.lazy:
            what = type(executor).__name__
            msg = f"{cls.__name__}: {what} runs what is loaded, so it needs lazy = True"
            raise TypeError(msg)

    @classmethod
    def opens_at(cls) -> nu.StrArg:
        """The Block a ``lazy`` one opens at, the first that is loaded. ``""`` for its usual end.

        One that begins at its newest Blocks loads from there up to those.
        """
        return ""

    @classmethod
    def load_from(cls, block: nu.StrArg) -> nu.Nu:
        """Have a ``lazy`` one load from this Block on, as when it opens there. Nothing happens when it isn't one here.

        ::

            Book.load_from(block) >> ref.viewport.to_block(block)
        """
        first, block = cls.window, nu.Str(block)
        if cls._from_newest():
            nearer = it.takewhile(lambda id: id != block, blocks(reverse=cls.starts_newest()))
            far = most(Window.size.fallback(first), nu.Iterator(nearer).count() + 1)
            loads = kv.atomic(Window.size.set(far))
        else:
            loads = kv.atomic(Window.at.set(block) >> Window.above.set(0) >> Window.size.set(first))
        return nu.IfDo(is_block(Cell.from_id(block)), loads)

    @classmethod
    def around(cls, program: nu.Nu, *, window: bool) -> nu.Nu:
        """With ``lazy``: the store of what is loaded, for whoever shows or runs it."""
        if not cls.lazy or not (window or cls.executor.windowed):
            return program
        begins = logged(nu.let(cls.load_from, block=cls.opens_at()))
        both = begins >> nu.ParallelAsync(kept(loading(cls._loaded())), program)
        return nu.With(kv.memory_navigator(tags=(Window,)), body=both)

    @classmethod
    def _from_newest(cls) -> bool:
        return cls.newest_first or cls.starts_newest()

    @classmethod
    def _loaded(cls) -> nu.List:
        """What is to be loaded now."""
        size = kv.atomic(Window.size.fallback(cls.window))
        if cls._from_newest():
            return newest(size, cls.page, from_end=cls.starts_newest())
        return oldest(size)

    @classmethod
    def _room(cls, more: nu.IntArg, *, up: nu.BoolArg = False, down: nu.BoolArg = True) -> nu.Nu:
        """Have ``more`` Blocks loaded than there are now, on one side of the Block it is around or on both."""

        def write(now: nu.Ref, at: nu.Ref) -> nu.Nu:
            # Worked out now, and not taken from ``Window.ids``: two asks at once each get their own.
            ids = nu.List(now)
            above = nu.If(ids.contains(at), ids.index(at), 0)
            size = most(Window.size.fallback(cls.window), ids.len() - nu.Int(above) + more)
            higher = Window.above.set(nu.Int(above) + more)
            return kv.atomic(nu.IfDo(up, higher) >> nu.IfDo(down, Window.size.set(size)))

        at = anchor()
        return nu.let(write, now=cls._loaded(), at=at)

    @classmethod
    def shown(cls) -> tuple[nu.List, nu.Nu]:
        """All of them, and with ``lazy`` those that are loaded."""
        return loaded() if cls.lazy else super().shown()

    @classmethod
    def reactions(cls, ref: PageRunRef) -> list[nu.Nu]:
        """With ``lazy``: loads more when it is asked to."""
        if not cls.lazy:
            return []

        def more(asked: nu.Ref) -> nu.Nu:
            edge = nu.Str(asked["edge"])
            if cls._from_newest():
                grows = START if cls.starts_newest() else END
                return logged(nu.IfDo(edge == grows, cls._room(cls.page)), ref)
            opened = anchor() != ""
            up, down = nu.And(edge == START, opened), edge == END
            return logged(cls._room(cls.page, up=up, down=down), ref)

        return [nu.ReactEvery(ref.arrangement.on_near_edge(), more)]

    @classmethod
    def show(cls, ref: PageRunRef) -> nu.Nu:
        """Sends what comes, goes and moves, and never the whole again."""
        ids, change = cls.shown()
        on = ref.arrangement

        def paint(now: nu.Ref, there: nu.Ref) -> nu.Nu:
            first = nu.Object(there).is_(None)
            sent = nu.IfDo(first, on.insert(now), send(on, nu.If(first, [], there), now))
            return sent >> there.set(now)

        painted = nu.let(
            lambda there: nu.Reconcile(change, nu.let(lambda now: paint(now, there), now=ids)),
            there=None,
        )
        # A part that begins again doesn't know what is there.
        painted = on.clear() >> painted
        if not cls.lazy:
            return painted
        there = nu.WaitUntil(change, kv.atomic(Window.ids.exists()))
        return there >> painted

    @classmethod
    def put(
        cls,
        ids: nu.ListArg[str],
        at: nu.DictArg[str, object],
        ensure: nu.Nu = nu.Noop(),  # noqa: B008
    ) -> nu.Nu:
        """In one commit. A Block that comes to an end of what is loaded is loaded too."""
        placed = super().put(ids, at, ensure)
        if not cls.lazy:
            return placed
        come = Cells.of(nu.List(ids)).exclude(is_block).count()
        return cls._room(come, up=anchor() != "") >> placed
