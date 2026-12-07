"""What a kind can do: one runtime checkable protocol per capability, checked on the class.

A kind's verbs are plain classmethods, duck typed. A consumer checks the one
it needs on the class, ``isinstance(File, SupportsRender)``, by name only,
never by signature. The spec requires none of them.

- :class:`SupportsMatch`: ``match(item, **question)``, whether an item answers a question. :func:`~.search.search` needs it.
- :class:`SupportsRender`: ``render(item)``, the item drawn in full.
- :class:`SupportsForm`: ``form(...)``, the add and edit ui.
- :class:`SupportsSearchForm`: ``search_form()``, the search filters ui, its values ``match``'s keywords.
- :class:`SupportsRepr`: ``repr(item)``, the item as plain data, for agents and programs, never ui.
- :class:`SupportsStr`: ``str(item) -> nu.Str``, the item as one line of text; falls back to ``repr``.

They read the class only, so they work on an embedded Entity too, one held
inside another Shape: ``Person.render(film.director)``.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


__all__ = [
    "SupportsForm",
    "SupportsMatch",
    "SupportsRender",
    "SupportsRepr",
    "SupportsSearchForm",
    "SupportsStr",
]


@runtime_checkable
class SupportsMatch(Protocol):
    """A kind with ``match(item, **question) -> nu.Bool``: what a search asks of each item."""

    def match(self, *args: Any, **kwargs: Any) -> Any: ...  # noqa: ANN401, D102


@runtime_checkable
class SupportsRender(Protocol):
    """A kind with ``render(item) -> nu.Nu``: the item drawn in full, as bare ui chains."""

    def render(self, *args: Any, **kwargs: Any) -> Any: ...  # noqa: ANN401, D102


@runtime_checkable
class SupportsForm(Protocol):
    """A kind with ``form(...) -> nu.Nu``: ui chains drawing a new item's fields, or editing an item given its ref.

    Not ``add``: where the item is kept, and under which key, is the caller's.
    """

    def form(self, *args: Any, **kwargs: Any) -> Any: ...  # noqa: ANN401, D102


@runtime_checkable
class SupportsSearchForm(Protocol):
    """A kind with ``search_form() -> nu.Nu``: ui chains drawing the search filters, its values ``match``'s keywords.

    One input per keyword, named by it, typed as ``match`` takes it. Drawn
    in a form, the form's values are what a search plane passes to
    :func:`~.search.search`, a filter left blank asking nothing.
    """

    def search_form(self, *args: Any, **kwargs: Any) -> Any: ...  # noqa: ANN401, D102


@runtime_checkable
class SupportsRepr(Protocol):
    """A kind with ``repr(item) -> nu.Nu``: the item's structure as plain data, never ui.

    What an agent or a program reads: a dict, list, str or number, typically
    a dict of the item's fields. Drawing the item is ``render``'s.
    """

    def repr(self, *args: Any, **kwargs: Any) -> Any: ...  # noqa: ANN401, D102


@runtime_checkable
class SupportsStr(Protocol):
    """A kind with ``str(item) -> nu.Str``: the item as one line of text, for display.

    As in Python: a consumer showing a kind without ``str`` falls back to
    ``nu.Str(Kind.repr(item))``. A search hit shows it.
    """

    def str(self, *args: Any, **kwargs: Any) -> Any: ...  # noqa: ANN401, D102
