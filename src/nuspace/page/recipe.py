"""For the Recipes of Pages and Blocks: making one, putting it in place, and both at once.

What nuspace reads of the ``attributes`` of a Recipe::

    from nucell.recipe import Recipe
    from nuspace.page import made

    def new_report():
        return made("report", cls=["page", "mp-proc"], spec="mine.report", version="1")

    REPORT = Recipe("report", "The numbers.", new_report, {"title": "Report", "is_page": True})

- ``title`` and ``icon``, for the menus.
- ``group``: one word that the menus can be narrowed to, such as ``media``.
- ``is_page``: ``+`` offers it, and so does the sidebar.
- ``is_block``: ``/`` offers it. A Recipe may be both.
- ``is_heavy``: it does heavy synchronous work, so it runs in a worker when it is picked in a
  window. It should do that work before it writes, as a commit that is open holds up all who write.

Of the last three only ``True`` counts, and what is left out is not.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv as kv
from nu.lang import UNSET
from nucell.cell import Cell, make
from nucell.errors import Refused
from nucell.recipe import find_recipe, use
from nucell_std.pool import in_process


if TYPE_CHECKING:
    from collections.abc import Callable

    from nucell.recipe import Recipe


__all__ = ["add", "can_go", "is_set", "made", "put", "spec_args", "use_asked"]


def made(
    name: nu.StrArg,
    *,
    cls: nu.ListArg[str],
    spec: nu.StrArg,
    version: nu.StrArg,
    args: nu.StrArg = "",
    keep: Callable[[nu.Ref], nu.Nu] | None = None,
) -> nu.List[str]:
    """Make one Cell with content, a top, and yield its id in a list. The body of most Recipes.

    ::

        import nustd.kv as kv
        from nucell_std.state import state
        from nuspace.page import made
        from nuspace.std.blocks import Text

        def markdown(text=""):
            return made(
                "markdown", cls=["block", "prose"], spec="nuspace.markdown", version="0.1.0",
                keep=lambda id: kv.atomic(state(Text, id).text.set(text)),
            )

    Args:
        name: What it is called until somebody renames it.
        cls: Its class. ``block`` makes it a Block, ``page`` and ``mp-proc`` a Page.
        spec: As in :func:`nucell.cell.make`.
        version: As in :func:`nucell.cell.make`.
        args: As in :func:`nucell.cell.make`.
        keep: From its id to what sets up its State.
    """

    def ids(id: nu.Ref) -> nu.Nu:
        new = make(name, cls=cls, spec=spec, version=version, args=args, into=id)
        if keep is not None:
            new = new >> keep(id)
        return nu.let(lambda _: nu.List.of(id), _=new)

    return nu.List(nu.let(ids, id=""))


def _free_name(parent: Cell, name: nu.Str) -> nu.Str:
    """``name``, or the first of ``name-2``, ``name-3`` and so on that no child of ``parent`` has.

    Past a hundred not all are tried, so it may leave out one that was given up.
    """

    def numbered(nr: nu.Ref) -> nu.Str:
        return nu.Str(nu.If(nu.Int(nr) == 1, name, name + "-" + nu.str(nr)))

    def is_free(nr: nu.Ref) -> nu.Bool:
        return (parent / numbered(nr)).exists().not_()

    def after(nr: nu.Ref) -> nu.Int:
        return nu.Int(nr) + nu.If(nu.Int(nr) < 100, 1, 100)

    def first(free: nu.Ref) -> nu.Nu:
        # Past a hundred the ones it went over are tried too, up to the free one.
        start = nu.If(nu.Int(free) > 100, nu.Int(free) - 99, free)
        return nu.StepUntil(start, lambda nr: nu.Int(nr) + 1, is_free)

    found = nu.let(first, free=nu.StepUntil(1, after, is_free))
    return nu.Str(nu.let(numbered, nr=found))


def can_go(ids: nu.ListArg[str], parent: nu.StrArg) -> nu.Nu:
    """Refuse to put these Cells into ``parent`` when one of them, or that one, is not in the space.

    For what is moved by hand, as somebody else may have taken it out meanwhile.

    Raises:
        Refused: One is not in the space, or ``parent`` is one of them or inside one.
    """
    into = Cell.from_id(parent)

    def there(id: nu.StrArg) -> nu.Nu:
        gone = Cell.from_id(id).path().is_null()
        return nu.Reject(gone, "cell ", id, " is not in the space", exc_cls=Refused)

    def one(id: nu.Ref) -> nu.Nu:
        itself = Cell.from_id(id).contains(into)
        return there(id) >> nu.Reject(itself, "cell ", parent, " is inside ", id, exc_cls=Refused)

    return kv.atomic(there(parent) >> nu.ForEachDo(ids, one))


def put(
    ids: nu.ListArg[str], parent: nu.StrArg, *, after: nu.StrArg = "", before: nu.StrArg = ""
) -> nu.Nu:
    """Put these Cells into ``parent``, side by side and in this order. One commit.

    They come last when neither ``after`` nor ``before`` is a child of it, or is one of them. Each
    leaves where it was, if it was anywhere, and gets a name that is free there. One that is
    inside already keeps its name.

    Args:
        ids: The Cells.
        parent: The Cell they go in.
        after: The child they come right after.
        before: The child they come right before, when there is no ``after``.
    """
    into = Cell.from_id(parent)

    def one(id: nu.Ref, near: nu.Ref) -> nu.Nu:
        cell, beside = Cell.from_id(id), Cell.from_id(near)
        # Out first, so that it is in the way of no name, its own too.
        renamed = cell.detach() >> cell.set_name(_free_name(into, cell.name))
        comes = nu.IfDo(cell.parent().fallback("") != into.id, renamed)
        there = nu.And(near != id, beside.parent().fallback("") == into.id)
        # The next one goes after this one.
        seated = nu.IfDo(nu.Str(after) != "", beside.after(id) >> near.set(id), beside.before(id))
        return comes >> nu.IfDo(there, seated, into.append(id))

    near = nu.If(nu.Str(after) != "", after, before)
    return kv.atomic(nu.let(lambda near: nu.ForEachDo(ids, lambda id: one(id, near)), near=near))


@nu.host
def _Source(given: dict[str, object]) -> str:  # noqa: N802
    return f"args = {given!r}" if given else ""


def spec_args(**given: object) -> nu.Str:
    """The args of a Spec as source, for :func:`made`. What is ``UNSET`` is left out.

    ::

        from nu.lang import UNSET
        from nuspace.page import made, spec_args

        def new_board(width=UNSET):
            args = spec_args(width=width)
            return made("board", cls=["page", "mp-proc"], spec="mine.board", version="1", args=args)

    The values are plain ones: text, numbers, lists and dicts of them.
    """
    return nu.Str(_Source(nu.Dict.of(**{k: v for k, v in given.items() if v is not UNSET})))


def is_set(recipe: Recipe, name: str) -> bool:
    """Whether this attribute of it is ``True``, and not only something that passes for it."""
    return recipe.attributes.get(name) is True


@nu.host
def _Asked(recipe: str) -> nu.Nu:  # noqa: N802
    using = use(recipe)
    return in_process(using) if is_set(find_recipe(recipe), "is_heavy") else using


def use_asked(recipe: nu.StrArg) -> nu.List[str]:
    """``use`` for what a person picks in a window. One that ``is_heavy`` runs in a worker.

    So it doesn't block the process of the window or of the Page. It needs a ``pool``, which
    every Cell in a running space has.
    """
    return nu.List(nu.mrun(_Asked(recipe)))


def add(recipe: nu.StrArg, parent: nu.StrArg, /, **args: object) -> nu.List[str]:
    """Add what a Recipe makes to a Page, or to any other Cell, and yield the ids.

    ::

        import nuspace

        nuspace.add("nuspace.markdown", page, text="hi")

    :func:`~nucell.recipe.list_recipes` has all there are. A new Block comes
    last on its Page.

    Args:
        recipe: The id of the Recipe, one whose Cells can go anywhere.
        parent: The Cell to add to.
        **args: What the Recipe takes.

    Raises:
        Missing: No such Recipe or Cell.
        Exception: What the Recipe raises. Then nothing is added to ``parent``.
    """
    return nu.List(
        nu.let(lambda ids: nu.let(lambda _: ids, _=put(ids, parent)), ids=use(recipe, **args))
    )
