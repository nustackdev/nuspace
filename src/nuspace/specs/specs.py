"""The specs an extension registers, one per extension point. Plain data.

- :class:`PlaneSpec`: a plane ``+`` creates.
- :class:`CellSpec`: a cell ``/`` inserts.
- :class:`EntitySpec`: an entity kind cells keep items of and search finds.

A plane or cell spec is a named entry point and nothing more: its fields
describe it (for the picker, the ``/`` menu, a device), and its ``install``
makes whatever it stands for. The nodes, their names, classes, progs, child
planes and web views are the install's, never the spec's.
The install is the one way in, called directly:
``spec.install(spec, parent=, name=, id_into=, name_into=)``. An entity kind's verbs
live on its class (:class:`~nuspace.entity.Entity`); its spec says how a
space presents it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Callable

    import nu
    from nuspace.entity import BaseEntity


__all__ = ["CellSpec", "EntitySpec", "PlaneSpec"]


def _tuple(kind: str, name: str, tags: tuple[str, ...]) -> None:
    """Refuse ``tags`` spelled as a bare string."""
    if isinstance(tags, str):
        msg = f"{kind} {name!r}: tags is a tuple, eg ('default-for-prose',)"
        raise TypeError(msg)


@dataclass(frozen=True)
class PlaneSpec:
    """A plane ``+`` can create: a name, what the picker shows, and the install that makes it.

    Args:
        name: Installed by a package, it registers as ``<package>.<name>``,
            the registry key and what the planes made from it record as
            ``spec``.
        label: What the picker shows.
        group: The picker heading it sits under, ``""`` for none. Groups show
            in the order their first PlaneSpec registers; the ungrouped come
            last.
        icon: A lucide icon name, ``""`` for none (the UI draws a gricon of
            the spec's name). ``"lucide:<name>"``, ``"emoji:<char>"`` and
            ``"gricon:<seed>"`` work too.
        description: One line for the picker.
        tags: Free strings for devices and ui. nuspace never reads them.
        autoseed: Installed at a space's init, never at open.
        install: Keyword, required. The nu tree that makes it, called
            ``install(spec, parent=, name=, id_into=, name_into=)``. With a
            ``parent`` (from ``+``, ``--with``, code) it makes its plane
            there, named ``name``, and sets ``id_into`` and ``name_into``
            (refs, either ``UNSET``) to the plane's id and name. With no
            parent (``UNSET``, seeding) it places and dedups as it likes.
            The name is the install's alone: ``name`` is one the caller
            really wants (typed); ``UNSET`` or ``""`` is none: the install's own, else the
            id. It records the spec on the node (``spec=`` on the add), by
            convention. It brackets itself.

    Raises:
        TypeError: ``tags`` is a bare string.
    """

    name: str
    label: str
    group: str = ""
    icon: str = ""
    description: str = ""
    tags: tuple[str, ...] = ()
    autoseed: bool = False
    install: Callable[..., nu.Nu] = field(kw_only=True)

    def __post_init__(self) -> None:
        _tuple("PlaneSpec", self.name, self.tags)


@dataclass(frozen=True)
class CellSpec:
    """A cell ``/`` can insert: a name, what the menu shows, and the install that makes it.

    Its install owns the cell: its prog, its name and its classes, the
    protocols the browser's sugar binds to (``web``, ``prose``). One spec
    per sugar is what typing on the input line creates: the first in
    registry order tagged ``default-for-<class>``.

    Args:
        name: Installed by a package, it registers as ``<package>.<name>``,
            the registry key and what the cells made from it record as
            ``spec``.
        label: What the menu shows.
        group: The ``/`` menu heading it sits under, ``""`` for none. Groups
            show in the order their first CellSpec registers; the ungrouped
            come last, under no heading.
        icon: What the menu draws beside it, spelled as :class:`PlaneSpec`'s
            ``icon``. ``""`` for the default.
        description: One line on what a cell made from it is for.
        tags: Free strings for devices and ui, eg ``default-for-prose``.
            nuspace never reads them.
        install: Keyword, required. The nu tree that makes one cell in
            plane ``parent``, called ``install(spec, parent=, name=,
            id_into=, name_into=)``, setting those refs to the cell's id and
            name. ``name`` is one the caller really wants; ``UNSET`` or ``""``
            is none: the install's own, else the id. It records the spec on
            the cell, by convention. It brackets itself.

    Raises:
        TypeError: ``tags`` is a bare string.
    """

    name: str
    label: str
    group: str = ""
    icon: str = ""
    description: str = ""
    tags: tuple[str, ...] = ()
    install: Callable[..., nu.Nu] = field(kw_only=True)

    def __post_init__(self) -> None:
        _tuple("CellSpec", self.name, self.tags)


@dataclass(frozen=True)
class EntitySpec:
    """An entity kind as a space presents it: the class, and what the search ui calls it.

    The kind's name is declared on the class alone, in full,
    ``class Text(Entity, name="nuverse.Text")``, and read here as
    :attr:`name`: the name it registers under and the store keys its items
    by. The package listing it must be the one the name starts with.

    Made, it checks the kind writes every item verb its root asks for:
    ``render`` and ``repr``, plus ``match``, ``search_fields`` and
    ``render_form`` for an :class:`~nuspace.entity.Entity`.

    Args:
        kind: The :class:`~nuspace.entity.BaseEntity` subclass: the Shape
            and the verbs.
        label: What the search ui calls the kind. Empty takes the class name.
        description: One line on what an item of the kind holds.
        icon: What the search ui draws beside it, spelled as
            :class:`PlaneSpec`'s ``icon``. ``""`` for the default.

    Raises:
        TypeError: ``kind`` is no named entity kind, or leaves an item verb
            unwritten.
    """

    kind: type[BaseEntity]
    label: str = ""
    description: str = ""
    icon: str = ""

    def __post_init__(self) -> None:
        from nuspace.entity import BaseEntity  # the entity package imports this one

        if not (isinstance(self.kind, type) and issubclass(self.kind, BaseEntity)):
            msg = f"EntitySpec kind {self.kind!r} is no BaseEntity subclass"
            raise TypeError(msg)
        if not self.kind.__kind__:
            msg = f"EntitySpec kind {self.kind.__qualname__} declares no name"
            raise TypeError(msg)
        missing = self.kind._missing_verbs()
        if missing:
            msg = (
                f"EntitySpec {self.name!r}: {self.kind.__qualname__} writes no {', '.join(missing)}"
            )
            raise TypeError(msg)
        if not self.label:
            object.__setattr__(self, "label", self.kind.__name__)

    @property
    def name(self) -> str:
        """The kind's full name, as its class declares it: ``nuverse.Text``."""
        return self.kind.__kind__
