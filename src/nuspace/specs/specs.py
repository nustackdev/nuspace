"""The specs an extension registers, one per extension point. Plain data.

- :class:`PlaneSpec`: a plane ``+`` creates, with :class:`WebOptions` when
  it shows on the web.
- :class:`CellSpec`: a cell ``/`` inserts.
- :class:`ContentSpec`: a content kind cells keep items of and search finds.

PlaneSpec and CellSpec are two front doors over one mechanism:
``nuspace.plane.add(parent, spec=...)`` and ``nuspace.cell.add(plane,
spec=...)`` make nodes from them (:mod:`.ops`). A plane spec nests its cells
and child planes, placed and named, so cells find each other by path
(``nuspace.at("../form")``). A content kind's
behaviors live on its class (:class:`~nuspace.shapes.content.Content`); its
spec says how a space presents it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Literal


if TYPE_CHECKING:
    from collections.abc import Callable

    import nu
    from nuspace.shapes.content import Content


__all__ = ["CellSpec", "ContentSpec", "PlaneSpec", "WebOptions"]


@dataclass(frozen=True)
class WebOptions:
    """How a plane made from a spec shows on the web: the flags of its view (``Web.views``).

    Every plane shows on the web; a spec without these makes a plane that
    shows with the defaults (editable unless system, ``doc`` wide).

    Args:
        editable: Its cells can be edited in the browser.
        width: How wide its content runs in a pane, at most: ``doc`` (the
            reading measure), ``board`` (a dashboard's) or ``full`` (the
            whole pane).
    """

    editable: bool = True
    width: Literal["doc", "board", "full"] = "doc"


@dataclass(frozen=True)
class PlaneSpec:
    """A plane ``+`` can create: data, seeded as is. No build hook.

    Its prog runs over its children; everything else it does lives in its
    cells: args, forms, lists, background work. Creating one seeds it: the
    plane, its cells and its child planes, one tree.

    Args:
        name: Installed by a package, it registers as ``<package>.<name>``,
            the registry key and what the planes created from it record as
            ``spec``.
        label: What the picker shows, and a new plane's name when it is free.
        icon: A lucide icon name, ``""`` for none. ``"lucide:<name>"`` and
            ``"emoji:<char>"`` work too.
        description: One line for the picker.
        meta: What a new plane's meta starts as.
        cells: Its cells, in order, each named by its spec's short name.
        planes: Child planes seeded under it, the same shape, in order, each
            named by its label.
        classes: What a new plane is, the tags rules match on.
        group: The picker heading it sits under, ``""`` for none. Groups show
            in the order their first PlaneSpec registers; the ungrouped come
            last.
        layout: The web layout of its cells, None for the default.
        web: How it shows on the web, None for a plane the web never shows.
        autoseed: Installed at the assembly's init (a space's creation),
            never at open.
        install: The nu tree that installs it, called ``install(spec, id=,
            parent=, name=)``: it adds the plane and whatever else it needs,
            places and dedups it, and is safe to run again. The placement is
            None when seeding; from the web's ``+`` it is the id the browser
            minted, the plane asked under and the name typed. None: the
            default (:func:`~nuspace.specs.install`).
        prog: Keyword, required: the plane's program over its children
            (eg nuverse's ``core.inproc-async``). No default.

    Raises:
        ValueError: ``prog`` is empty.
        TypeError: ``cells`` holds something other than CellSpecs, or
            ``classes`` is a bare string.
    """

    name: str
    label: str
    icon: str = ""
    description: str = ""
    meta: dict[str, Any] = field(default_factory=dict)
    cells: tuple[CellSpec, ...] = ()
    planes: tuple[PlaneSpec, ...] = ()
    classes: tuple[str, ...] = ()
    group: str = ""
    layout: dict[str, Any] | None = None
    web: WebOptions | None = None
    autoseed: bool = False
    install: Callable[..., nu.Nu] | None = None
    prog: str = field(kw_only=True)

    def __post_init__(self) -> None:
        if not self.prog:
            msg = f"PlaneSpec {self.name!r}: prog is required, a plane's program over its children"
            raise ValueError(msg)
        if isinstance(self.classes, str):
            msg = f"PlaneSpec {self.name!r}: classes is a tuple, eg ('web',)"
            raise TypeError(msg)
        stray = [c for c in self.cells if not isinstance(c, CellSpec)]
        if stray:
            msg = f"PlaneSpec {self.name!r}: cells are CellSpecs, got {stray!r}"
            raise TypeError(msg)


@dataclass(frozen=True)
class CellSpec:
    """Source for one cell, offered from the ``/`` menu.

    A cell made from it keeps the spec's classes: the protocols it promises,
    which the browser's sugar binds to, never to which spec made a cell. A
    class is a name, its promise written here. ``prose``: the cell draws
    exactly one document that registers a kit document handle (a kit
    ``MarkdownRef`` does on its own), and its value is markdown. Any spec
    whose cell keeps that promise declares it, whoever wrote it. A cell made
    from no spec, or from one no longer installed, has no classes and gets
    the plane's core behaviour only. ``web``: the cell draws on a tab, so
    the web device's rule wraps it when a pane runs it; a spec whose source
    draws declares it, a headless one never does.

    One spec per class is its default, what typing on the input line
    creates: a spec claims it with ``default_for``. When two installed specs
    claim the same class, the first in registration order wins, no error.

    Args:
        name: The new cell's name. Installed by a package, it registers
            as ``<package>.<name>``, the registry key and what the cells made
            from it record as ``spec``.
        label: What the menu shows.
        source: The cell's prog. A cell keeps what it edits or shows in
            content items (:mod:`nuspace.shapes.content`), where search finds them.
        description: One line on what a cell made from it is for.
        group: The ``/`` menu heading it sits under, ``""`` for none. Groups
            show in the order their first CellSpec registers; the ungrouped
            come last, under no heading.
        icon: What the menu draws beside it, spelled as :class:`PlaneSpec`'s
            ``icon``. ``""`` for the default.
        classes: The protocols its cells keep, ``("prose",)``.
        default_for: The classes it is the default of, each one of
            ``classes``.

    Raises:
        TypeError: ``classes`` or ``default_for`` is a bare string.
        ValueError: ``default_for`` names a class not in ``classes``.
    """

    name: str
    label: str
    source: str
    description: str = ""
    group: str = ""
    icon: str = ""
    classes: tuple[str, ...] = ()
    default_for: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if isinstance(self.classes, str) or isinstance(self.default_for, str):
            msg = f"CellSpec {self.name!r}: classes and default_for are tuples, eg ('prose',)"
            raise TypeError(msg)
        stray = [c for c in self.default_for if c not in self.classes]
        if stray:
            msg = f"CellSpec {self.name!r}: default_for {stray} not among classes {self.classes}"
            raise ValueError(msg)


@dataclass(frozen=True)
class ContentSpec:
    """A content kind as a space presents it: the class, and what the search ui calls it.

    The kind's name is declared on the class alone,
    ``class TextContent(Content[Text], name="Text")``, and read here as
    :attr:`name`. Installed by a package, it registers as
    ``<package>.<name>``, ``nuverse.Text``: the name the store keys its
    items by (:func:`~nuspace.shapes.content.kind_name`).

    Args:
        kind: The :class:`~nuspace.shapes.content.Content` subclass: the schema
            and the behaviors.
        label: What the search ui calls the kind. Empty takes the class
            name, less a trailing ``Content``.
        description: One line on what an item of the kind holds.
        icon: What the search ui draws beside it, spelled as
            :class:`PlaneSpec`'s ``icon``. ``""`` for the default.

    Raises:
        TypeError: ``kind`` is no :class:`~nuspace.shapes.content.Content` subclass.
    """

    kind: type[Content[Any]]
    label: str = ""
    description: str = ""
    icon: str = ""

    def __post_init__(self) -> None:
        from nuspace.shapes.content import Content  # content imports this package

        if not (isinstance(self.kind, type) and issubclass(self.kind, Content)):
            msg = f"ContentSpec kind {self.kind!r} is no Content subclass"
            raise TypeError(msg)
        if not self.label:
            called = self.kind.__name__
            trimmed = called.endswith("Content") and called != "Content"
            object.__setattr__(self, "label", called[: -len("Content")] if trimmed else called)

    @property
    def name(self) -> str:
        """The kind's own name, as its class declares it: ``Text``."""
        return self.kind.name
