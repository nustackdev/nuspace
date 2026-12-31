"""The Recipe of a kind of Page."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nu.lang import UNSET, Unset
from nucell.recipe import Recipe
from nuspace.page import made, spec_args


if TYPE_CHECKING:
    import nu
    from nucell.spec import Spec


__all__ = ["page_recipe"]


def page_recipe(spec: Spec, about: str, *, tags: tuple[str, ...] = (), **attributes: str) -> Recipe:
    """A Recipe that makes an empty Page of the kind that ``spec`` is of, one of nuspace.

    It takes ``width``, ``frame`` and ``gutter``, for a Page that looks other than its kind::

        nuspace.add("nuspace.page", ROOT, width="full")
    """

    def new(
        width: nu.StrArg | Unset = UNSET,
        frame: nu.StrArg | Unset = UNSET,
        gutter: nu.BoolArg | Unset = UNSET,
    ) -> nu.Nu:
        return made(
            spec.name,
            # ``mp-proc``: each open Page is a process, its Blocks run in it.
            cls=["page", "mp-proc"],
            spec=f"nuspace.{spec.name}",
            version=spec.version,
            args=spec_args(width=width, frame=frame, gutter=gutter),
        )

    return Recipe(spec.name, about, new, attributes, tags)
