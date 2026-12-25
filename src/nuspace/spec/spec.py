"""``Spec``: a versioned function from args to a program."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nuspace.lang import is_spec_name


if TYPE_CHECKING:
    from collections.abc import Callable

    import nu


__all__ = ["Spec"]


@dataclass(frozen=True)
class Spec:
    """What the program of a cell is made from.

    ::

        def greeting(name, loud=False):
            return nu.print("HI" if loud else "hi", name)

        SPECS = (Spec("greeting", "0.1.0", greeting),)

    A package lists its Specs as an entry point, see :mod:`nuspace.spec.find`.
    The id of a Spec is ``<package>.<name>``.

    The same args give the same tree, always: a body reads no clock, no chance
    and no space. It doesn't ask which cell it is for: its program finds
    that in :class:`~nuspace.run.Here` when it runs.

    Args:
        name: Slugs with dots between them, ``agentic.simple``. Its own in the package.
        version: Written by hand, a new one for every change.
        body: A function that returns a Nu term. Its signature is the
            parameters. All are given by name, so ``*args`` stays empty and
            ``**kwargs`` takes any other name.

    Raises:
        ValueError: ``name`` or ``version`` is not such a text.
        TypeError: ``body`` can't be called.
    """

    name: str
    version: str
    body: Callable[..., nu.Nu]

    def __post_init__(self) -> None:
        if not is_spec_name(self.name):
            msg = f"the name of a Spec is slugs with dots between them, not {self.name!r}"
            raise ValueError(msg)
        if not (isinstance(self.version, str) and self.version):
            msg = f"the version of the Spec {self.name} is a text, not {self.version!r}"
            raise ValueError(msg)
        if not callable(self.body):
            msg = f"the body of the Spec {self.name} is a function, not {self.body!r}"
            raise TypeError(msg)
