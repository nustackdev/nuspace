"""``Entity``: the base of a kind of root entity. A plain Shape with a full name, nothing else.

A kind subclasses it and names itself in full, ``<package>.<Name>``::

    class File(nuspace.Entity, name="nuverse.File"):
        blob = nustd.kv.StrRef.slot()
        name = nustd.kv.StrRef.slot()

The name is its identity in the store, read off the class alone, so naming a
kind loads nothing: :func:`kind_name`. It is kept off the class's ``name``
attribute, which a kind may want as a slot, as File does.

The base has no verbs, on purpose: a default ``match`` or ``render`` would
make every kind pass its capability check (:mod:`.protocols`). What a kind
can do is the classmethods it defines.

Workers import this module: nothing here may pull in a server.
"""

from __future__ import annotations

from typing import ClassVar

import nu


__all__ = ["Entity", "kind_name"]


class Entity(nu.Shape):
    """A kind of root entity: a Shape with a full name. Subclass it with ``name="<package>.<Name>"``.

    Register it in an extension with an ``EntitySpec``. Its items sit under
    ``State.entities`` when kept in a cell's collection; held inside another
    Shape it is a plain Shape, its capabilities still read off the class.

    Raises:
        TypeError: A subclass declares no name.
        ValueError: The name is not ``<package>.<Name>``.
    """

    _entity_name: ClassVar[str] = ""

    def __init_subclass__(cls, name: str | None = None, **kwargs: object) -> None:
        super().__init_subclass__(**kwargs)
        if name is None:
            msg = f"{cls.__qualname__} declares no name: class {cls.__name__}(Entity, name=...)"
            raise TypeError(msg)
        package, dot, word = name.partition(".")
        if not (package and dot and word) or "." in word:
            msg = f"{cls.__qualname__}: a kind's name is <package>.<Name>, not {name!r}"
            raise ValueError(msg)
        cls._entity_name = name


def kind_name(kind: type[Entity]) -> str:
    """``kind``'s full name, ``nuverse.File``: what the store keys its items by.

    Read off the class, so it loads nothing: no registry, no extension.
    """
    return kind._entity_name
