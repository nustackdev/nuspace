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
    """Make one cell with content, a top, and yield its id in a list. The body of most Recipes.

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


@nu.host
def _FreeName(name: str, taken: list[str]) -> str:  # noqa: N802
    """``name``, or the first of ``name-2``, ``name-3`` and so on that is not taken."""
    free, number = name, 1
    while free in taken:
        number += 1
        free = f"{name}-{number}"
    return free


def put(ids: nu.ListArg[str], parent: nu.StrArg) -> nu.Nu:
    """Put these cells into ``parent`` as its last children, each under a name that is free there. One commit."""
    into = Cell.from_id(parent)
    names = into.children().map(lambda child: child.name).to_list()

    def one(id: nu.Ref) -> nu.Nu:
        cell = Cell.from_id(id)
        return cell.set_name(_FreeName(cell.name, names)) >> into.append(id)

    return kv.atomic(nu.ForEachDo(ids, one))


def add(recipe: nu.StrArg, parent: nu.StrArg, /, **args: object) -> nu.List[str]:
    """Add what a Recipe makes to a Page, or to any other cell, and yield the ids.

    ::

        add("nuspace.markdown", page, text="hi")

    :func:`~nucell.recipe.list_recipes` has all there are. A new Block comes
    last on its Page.

    Args:
        recipe: The id of the Recipe, one whose cells can go anywhere.
        parent: The cell to add to.
        **args: What the Recipe takes.

    Raises:
        Missing: No such Recipe or cell.
        Exception: What the Recipe raises. Then nothing is added to ``parent``.
    """
    return nu.List(
        nu.let(lambda ids: nu.let(lambda _: ids, _=put(ids, parent)), ids=use(recipe, **args))
    )
