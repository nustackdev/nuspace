"""``Page``: what every kind of Page is, from its class line to its Spec."""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

import nu
import nustd.ui as ui
from nucell.spec import Spec
from nucell_std.orchestration import restart_child
from nustd.ui.core import Write

from .arrangement import Arrangement
from .blocks import blocks, on_blocks_change
from .executors import supervise
from .failing import kept, logged
from .follow import follow
from .refs import here


if TYPE_CHECKING:
    from collections.abc import Callable

    from .refs import PageRunRef


__all__ = ["Page"]


_WIDTHS = ("doc", "board", "full")
_FRAMES = ("full", "bare")


class Page:
    """A kind of Page, as a class line: one arrangement, and what else its Blocks can do.

    ::

        class Board(Page, arrangement.Layout, membership.Add, viewport.Scroll):
            width = "board"

        BOARD = Board.spec("board", "0.1.0")

    What a kind does of its own goes into ``reactions``, as it does in each
    part of the line. All of them run, so none calls ``super()``::

        class Notes(Doc):
            @classmethod
            def reactions(cls, ref):
                return [nu.ReactEvery(ref.membership.on_remove(), lambda asked: logged(...))]

    They are terms for as long as the Page is open, side by side. One that
    fails begins again, and neither the Page nor its Blocks notice.

    What the browser has to know of a part before it draws, the part says in
    ``props``, by its name on the wire. All of them go out once, before the
    first Block shows. What none of them says is off.

    A kind is never instantiated. Its program finds the Page it is for when it runs.
    """

    #: How its Blocks run, see :mod:`.executors`. What fails here ends the Page.
    executor: ClassVar[Callable[[], nu.Nu]] = supervise

    #: How wide it is at most: ``doc`` to read, ``board`` for a dashboard, ``full`` for all there is.
    width: ClassVar[str] = "doc"
    #: What is around a Block: ``full`` for its menu and its ``+``, ``bare`` for nothing.
    frame: ClassVar[str] = "full"
    #: Whether there is empty space under the last Block.
    gutter: ClassVar[bool] = True

    @classmethod
    def props(cls) -> dict[str, object]:
        """How it looks."""
        return {"view.width": cls.width, "view.frame": cls.frame, "view.gutter": cls.gutter}

    @classmethod
    def reactions(cls, ref: PageRunRef) -> list[nu.Nu]:
        """What each Page does: a node for each Run of a Block, and running one again.

        Args:
            ref: Its place in the window.
        """

        def restart(asked: nu.Ref) -> nu.Nu:
            return logged(restart_child(asked["block"]))

        runs = follow(
            blocks().to_list(),
            on_blocks_change(),
            lambda run: ref[run],
            props=lambda cell: {"cls": cell.cls},
        )
        return [nu.ReactEvery(ref.on_block_restart(), restart), runs]

    @classmethod
    def _said(cls, name: str, *args: object) -> list:
        """What each part of the line that has a ``name`` of its own says, the base first."""
        parts = [vars(part)[name] for part in reversed(cls.__mro__) if name in vars(part)]
        return [part.__get__(None, cls)(*args) for part in parts]

    @classmethod
    def program(cls) -> nu.Nu:
        """Its program. It never ends by itself. Without a window it only runs the Blocks."""
        ref = here()
        props = {name: value for said in cls._said("props") for name, value in said.items()}
        reactions = [kept(one) for said in cls._said("reactions", ref) for one in said]
        # Shows its Blocks last: from then on somebody types, and what nobody hears is lost.
        drawn = kept(Write(ref, props)) >> nu.ParallelAsync(*reactions, kept(cls.show(ref)))
        return nu.ParallelAsync(nu.IfDo(nu.FabricRef(ui.Session).exists(), drawn), cls.executor())

    @classmethod
    def spec(cls, name: str, version: str) -> Spec:
        """The Spec of this kind, for the ``SPECS`` of a package.

        Args:
            name: As for a :class:`~nucell.spec.Spec`.
            version: As for a :class:`~nucell.spec.Spec`.

        Raises:
            TypeError: The class line has no arrangement, or more than one.
            ValueError: It has a ``width`` or a ``frame`` that there is none of.
        """
        line = [part for part in cls.__mro__ if Arrangement in part.__bases__]
        if len(line) != 1:
            has = ", ".join(part.__name__ for part in line) or "none"
            msg = f"a Page has one arrangement, and the class line of {cls.__name__} has {has}"
            raise TypeError(msg)
        for value, known in ((cls.width, _WIDTHS), (cls.frame, _FRAMES)):
            if value not in known:
                msg = f"{cls.__name__} has {value!r}, which is none of {', '.join(known)}"
                raise ValueError(msg)
        return Spec(name, version, cls.program)
