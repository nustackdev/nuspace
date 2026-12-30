"""``Arrangement``: where the Blocks of a Page sit, and all that is asked of them."""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

import nu
import nustd.kv as kv
from nucell.cell import Cell, Cells
from nucell.errors import Refused
from nucell.recipe import use
from nucell.run import Here
from nucell_std.orchestration import restart_child
from nuspace.page.blocks import all_blocks, is_block
from nuspace.page.category import Category
from nuspace.page.failing import logged
from nuspace.page.recipe import can_go, put

from .ref import LIST


if TYPE_CHECKING:
    from nuspace.page.executors import Executor
    from nuspace.page.refs import PageRunRef


__all__ = ["Arrangement"]


class Arrangement(Category):
    """Where the Blocks of a Page sit. A class line has one at most, built directly on this.

    One of your own says its ``kind`` and has a :meth:`show`. The rest is here, for Blocks in the
    order nucell keeps::

        import nu
        from nuspace.page import Page, all_blocks, arrangement, blocks

        class Backwards(arrangement.Arrangement):
            kind = "list"

            @classmethod
            def show(cls, ref):
                ids, change = blocks(reverse=True).to_list(), all_blocks()[1]
                return nu.Reconcile(change, ref.arrangement.clear() >> ref.arrangement.insert(ids))

        class Inbox(Page, Backwards):
            pass

    It does all that is asked of the Blocks: to add, to remove, to bring back, and to put one
    somewhere, from this Page or another. So each switch can be turned on while the Page is open::

        ref.membership.set_remove(True)
    """

    category: ClassVar[str] = "arrangement"
    #: ``list`` or ``layout``, for the browser: one below the other, or in rows.
    kind: ClassVar[str] = ""
    #: Whether a person may move Blocks from the start, and make columns wider. A ``layout``
    #: needs a :meth:`put` of its own for it, which takes rows, and offers none without.
    arrangement_enabled: ClassVar[bool] = True
    #: Whether the browser asks for more Blocks near an end.
    lazy: ClassVar[bool] = False

    @classmethod
    def check(cls, executor: Executor) -> None:
        """Refuse one that says no ``kind``, or can't show itself."""
        if vars(Arrangement)["show"].__func__ is cls.show.__func__:
            msg = (
                f"{cls.__name__}: its arrangement needs a method show(ref), which sends the Blocks"
            )
            raise TypeError(msg)
        if not cls.kind:
            msg = f"{cls.__name__}: its arrangement needs a kind, list or layout"
            raise TypeError(msg)

    @classmethod
    def enable(cls, ref: PageRunRef) -> nu.Nu:
        """Says its kind, and what a person may do."""
        moves = cls.kind == LIST or cls.put.__func__ is not vars(Arrangement)["put"].__func__
        return ref.arrangement.enable(cls.kind, cls.arrangement_enabled and moves, cls.lazy)

    # --- what each of them says ---

    @classmethod
    def shown(cls) -> tuple[nu.List, nu.Nu]:
        """The ids of the Blocks that are there for the browser, and what tells that they are others."""
        return all_blocks()

    @classmethod
    def show(cls, ref: PageRunRef) -> nu.Nu:
        """Keep the browser shown where the Blocks sit. The one thing each has to say."""
        raise NotImplementedError

    @classmethod
    def put(
        cls,
        ids: nu.ListArg[str],
        at: nu.DictArg[str, object],
        ensure: nu.Nu = nu.Noop(),  # noqa: B008
    ) -> nu.Nu:
        """Put these Cells on this Page, side by side at one spot. They never show anywhere else before.

        Only in the program of the Page, as in its ``reactions``. From anywhere else it is
        :func:`nuspace.add` for what a Recipe makes, and :func:`nuspace.page.put` for any Cell::

            import nu
            import nustd.kv as kv
            from nucell.recipe import use
            from nucell_std.state import state
            from nuspace.page import Page, arrangement, logged

            class Asked(nu.Shape):
                text = kv.StrRef.slot()

            class Answers(Page, arrangement.List):
                @classmethod
                def reactions(cls, ref):
                    text = state(Asked).text
                    new = use("nuspace.markdown", text=kv.atomic(text.fallback("")))
                    first = nu.let(lambda ids: cls.put(ids, {}), ids=new)
                    return [nu.ReactEvery(kv.atomic(text.on_change()), lambda _: logged(first, ref))]

        Args:
            ids: The Cells, wherever they are. One of this Page moves.
            at: ``{"after": <Block>}``, ``{"before": <Block>}``, or ``{}`` for last. For a Layout
                also ``{"rows": [...]}``, all rows with these in them.
            ensure: What has to hold as they are moved, else nothing is.
        """
        at = nu.Dict(at)
        after, before = at.get_item("after", ""), at.get_item("before", "")
        return kv.atomic(ensure >> put(ids, Here.cell, after=after, before=before))

    @classmethod
    def remove(cls, ids: nu.ListArg[str]) -> nu.Nu:
        """Take these Blocks out of the space. What is no Block here is left alone."""
        return kv.atomic(Cells.of(nu.List(ids)).filter(is_block).detach())

    @classmethod
    def restore(
        cls,
        ids: nu.ListArg[str],
        at: nu.DictArg[str, object],
        ensure: nu.Nu = nu.Noop(),  # noqa: B008
    ) -> nu.Nu:
        """Bring back what was removed. ``at`` is where it was, as the window knows it, else as :meth:`put`."""
        return cls.put(ids, at, ensure)

    # --- what is asked ---

    @classmethod
    def reactions(cls, ref: PageRunRef) -> list[nu.Nu]:
        """Doing what is asked. What can't be done is told to the person."""
        me = Cell.from_id(Here.cell)
        here = nu.Reject(me.path().is_null(), "this page is not in the space", exc_cls=Refused)

        def add(asked: nu.Ref) -> nu.Nu:
            def to_page(ids: nu.Ref) -> nu.Nu:
                # Who asked knows it before it shows, to keep the text that waits for it in sight.
                answer = ref.membership.added(asked["token"], block=nu.List(ids).first_elem())
                return here >> answer >> cls.put(ids, asked["at"], here)

            return nu.TryCatch(
                nu.let(to_page, ids=use(asked["recipe"])),
                catch=lambda error: ref.membership.added(asked["token"], error=nu.str(error)),
            )

        def remove(asked: nu.Ref) -> nu.Nu:
            return logged(cls.remove(asked["blocks"]), ref)

        def restore(asked: nu.Ref) -> nu.Nu:
            ids = nu.List(asked["blocks"])
            # Somebody else may have it by now.
            free = nu.ForEachDo(
                ids,
                lambda id: nu.Ensure(
                    Cell.from_id(id).is_top(),
                    "cell ",
                    id,
                    " is somewhere else now",
                    exc_cls=Refused,
                ),
            )
            return logged(cls.restore(ids, asked["at"], here >> free), ref)

        def place(asked: nu.Ref) -> nu.Nu:
            ids = nu.List(asked["blocks"])
            return logged(cls.put(ids, asked["at"], can_go(ids, Here.cell)), ref)

        def restart(asked: nu.Ref) -> nu.Nu:
            return logged(restart_child(asked["block"]), ref)

        heard = [
            (ref.on_block_restart(), restart),
            (ref.membership.on_add(), add),
            (ref.membership.on_remove(), remove),
            (ref.membership.on_restore(), restore),
            (ref.arrangement.on_place(), place),
        ]
        return [nu.ReactEvery(event, act) for event, act in heard]
