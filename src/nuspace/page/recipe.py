"""For the Recipes of Pages and Blocks: making one, putting it in place, and both at once."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv as kv
from nucell.cell import Cell, make
from nucell.recipe import use


if TYPE_CHECKING:
    from collections.abc import Callable


__all__ = ["add", "made", "put"]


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


def put(ids: nu.ListArg[str], parent: nu.StrArg) -> nu.Nu:
    """Put these Cells into ``parent`` as its last children, each under a name that is free there. One commit.

    They leave where they were, if they were anywhere.
    """
    into = Cell.from_id(parent)

    def one(id: nu.Ref) -> nu.Nu:
        cell = Cell.from_id(id)
        # Out first, so that it is in the way of no name, its own too.
        return cell.detach() >> cell.set_name(_free_name(into, cell.name)) >> into.append(id)

    return kv.atomic(nu.ForEachDo(ids, one))


def add(recipe: nu.StrArg, parent: nu.StrArg, /, **args: object) -> nu.List[str]:
    """Add what a Recipe makes to a Page, or to any other Cell, and yield the ids.

    ::

        add("nuspace.markdown", page, text="hi")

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
