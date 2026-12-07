"""What a kind can do: one runtime checkable protocol per capability, checked on the class.

A kind's verbs are plain classmethods, duck typed. A consumer checks the one
it needs on the class, ``isinstance(File, SupportsRender)``, by name only,
never by signature. The spec requires none of them.

- :class:`SupportsMatch`: ``match(item, **question)``, whether an item answers a question. :func:`~.search.search` needs it.
- :class:`SupportsRender`: ``render(item)``, the item drawn in full.
- :class:`SupportsForm`: ``form(...)``, the add and edit ui.
- :class:`SupportsRepr`: ``repr(item)``, the short line, eg a search hit.

They read the class only, so they work on an embedded entity too, one held
inside another Shape: ``Person.render(film.director)``.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


__all__ = ["SupportsForm", "SupportsMatch", "SupportsRender", "SupportsRepr"]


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
    """A kind with ``form(...)``: the ui to add or edit an item."""

    def form(self, *args: Any, **kwargs: Any) -> Any: ...  # noqa: ANN401, D102


@runtime_checkable
class SupportsRepr(Protocol):
    """A kind with ``repr(item) -> nu.Nu``: the item as one short line, as bare ui chains."""

    def repr(self, *args: Any, **kwargs: Any) -> Any: ...  # noqa: ANN401, D102
