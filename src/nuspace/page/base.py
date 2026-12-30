"""``Page``: what every kind of Page is, from its class line to its Spec."""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

import nu
from nu.lang import UNSET, Unset
from nucell.spec import Spec

from .arrangement import Arrangement
from .arrangement.ref import NONE
from .blocks import follow_blocks
from .category import in_window
from .executors import Executor, supervise
from .failing import kept, logged
from .follow import follow
from .membership import Membership
from .refs import here
from .view import FRAMES, WIDTHS


if TYPE_CHECKING:
    from .refs import PageRunRef


__all__ = ["Page"]


class Page:
    """A kind of Page, as a class line: an arrangement, and what else its Blocks can do.

    ::

        from nuspace.page import Page, arrangement, membership, viewport

        class Board(Page, arrangement.Layout, membership.Add, viewport.Scroll):
            width = "board"

        BOARD = Board.spec("board", "0.1.0")

    What a kind does of its own goes into ``reactions``, as it does in each
    part of the line. All of them run, so none calls ``super()``::

        import nu
        import nustd.kv as kv
        from nucell_std.state import state
        from nuspace.page import Page, arrangement, logged, viewport

        class Seen(nu.Shape):
            top = kv.FloatRef.slot()

        class Slides(Page, arrangement.List, viewport.Scroll):
            @classmethod
            def reactions(cls, ref):
                def keep(said):
                    return logged(kv.atomic(state(Seen).top.set(nu.float(said["top"]))), ref)

                return [nu.ReactEvery(ref.viewport.on_scrolled(), keep)]

    They are terms for as long as a window shows the Page, side by side. One that
    fails begins again, and neither the Page nor its Blocks notice. A kind can also say
    ``around`` and ``check``, see :class:`~.category.Mixin`.

    What a person may do is a switch of the line, ``add_enabled = False`` or
    ``arrangement_enabled = False``. The browser is told before the first Block shows, and
    ``ref.membership.set_add(True)`` turns it on while the Page is open.

    A line with no arrangement runs its Blocks and shows none.

    A kind is never instantiated. Its program finds the Page it is for when it runs.
    """

    #: How its Blocks run, see :mod:`.executors`. What fails here ends the Page.
    executor: ClassVar[Executor] = supervise()

    #: How wide it is at most: ``doc`` to read, ``board`` for a dashboard, ``full`` for all there is.
    width: ClassVar[str] = "doc"
    #: What is around a Block: ``full`` for its menu and its ``+``, ``bare`` for nothing.
    frame: ClassVar[str] = "full"
    #: Whether there is empty space under the last Block.
    gutter: ClassVar[bool] = True

    @classmethod
    def check(cls, executor: Executor) -> None:
        """Refuse a class line that is no kind of Page."""
        line = [part.__name__ for part in cls.__mro__ if Arrangement in part.__bases__]
        if len(line) > 1:
            msg = f"a Page has one arrangement, and the class line of {cls.__name__} has {', '.join(line)}"
            raise TypeError(msg)
        if issubclass(cls, Membership) and not line:
            msg = f"{cls.__name__} has Blocks added or removed, so it needs an arrangement: List or Layout"
            raise TypeError(msg)
        missing = [part.__name__ for part in executor.requires if not issubclass(cls, part)]
        if missing:
            what = type(executor).__name__
            msg = f"{cls.__name__}: {what} needs {', '.join(missing)} in the class line"
            raise TypeError(msg)
        for value, known in ((cls.width, WIDTHS), (cls.frame, FRAMES)):
            if value not in known:
                msg = f"{cls.__name__} has {value!r}, which is none of {', '.join(known)}"
                raise ValueError(msg)

    @classmethod
    def _each(cls, name: str) -> list:
        """What each class of the line that defines ``name`` itself has there, the base first."""
        parts = [part for part in reversed(cls.__mro__) if name in vars(part)]
        return [vars(part)[name].__get__(None, cls) for part in parts]

    @classmethod
    def _around(cls, program: nu.Nu, *, window: bool) -> nu.Nu:
        for around in cls._each("around"):
            program = around(program, window=window)
        return program

    @classmethod
    def _shown(cls, ref: PageRunRef, view: nu.Nu) -> nu.Nu:
        """All it does in a window."""
        said = [part for part in cls.__mro__ if vars(part).get("category")]
        enabled = [vars(part)["enable"].__get__(None, cls)(ref) for part in said]
        # Each on its own: one that is wrong is told, and the Page shows as if it had said nothing.
        first = [logged(one, ref) for one in (view, *enabled)]
        parts = [kept(one) for reactions in cls._each("reactions") for one in reactions(ref)]
        # It shows its Blocks last: from then on somebody types, and what nobody hears is lost.
        if not issubclass(cls, Arrangement):
            first.append(ref.arrangement.enable(NONE, False))
        else:
            ids, change = cls.executor.cells(cls)
            nodes = follow(ids, change, lambda run: ref[run], props=lambda one: {"cls": one.cls})
            parts += [kept(nodes), kept(cls.show(ref))]
        return nu.Sequential(*first, nu.ParallelAsync(*parts))

    @classmethod
    def program(
        cls,
        *,
        executor: Executor | Unset = UNSET,
        width: nu.StrArg | Unset = UNSET,
        frame: nu.StrArg | Unset = UNSET,
        gutter: nu.BoolArg | Unset = UNSET,
    ) -> nu.Nu:
        """Its program, and the body of its Spec. It never ends by itself. Without a window it only runs the Blocks.

        So what it takes can be in the args of a Page: ``args = {"width": "board"}``.

        Args:
            executor: In place of that of the class.
            width: In place of that of the class.
            frame: In place of that of the class.
            gutter: In place of that of the class.

        Raises:
            TypeError: The class line can't be.
            ValueError: It has a ``width`` or a ``frame`` that there is none of.
        """
        if executor is not UNSET:
            # A line of its own, so that each part that reads ``cls.executor`` finds the one that runs.
            line = type(cls.__name__, (cls,), {"executor": executor})
            return line.program(width=width, frame=frame, gutter=gutter)
        for check in cls._each("check"):
            check(cls.executor)
        ref = here()
        view = ref.view.set(
            cls.width if width is UNSET else width,
            cls.frame if frame is UNSET else frame,
            cls.gutter if gutter is UNSET else gutter,
        )
        runs = cls.executor.term(cls)
        shown = nu.ParallelAsync(runs, cls._shown(ref, view))
        either = nu.IfDo(
            in_window(), cls._around(shown, window=True), cls._around(runs, window=False)
        )
        return follow_blocks(either, all=not cls.executor.windowed)

    @classmethod
    def spec(cls, name: str, version: str) -> Spec:
        """The Spec of this kind, for the ``SPECS`` of a package.

        Args:
            name: As for a :class:`~nucell.spec.Spec`.
            version: As for a :class:`~nucell.spec.Spec`.

        Raises:
            TypeError: As :meth:`program`.
            ValueError: As :meth:`program`.
        """
        for check in cls._each("check"):
            check(cls.executor)
        return Spec(name, version, cls.program)
