"""What is raised when something is refused. One type per reason, all a :class:`NuspaceError`."""

from __future__ import annotations


__all__ = ["Exists", "Missing", "NuspaceError", "Refused", "Unbuildable"]


class NuspaceError(Exception):
    """Base of every error here. Catch it to handle them all alike."""


class Missing(NuspaceError):  # noqa: N818 -- named by the reason
    """No such cell, Spec or run."""


class Exists(NuspaceError):  # noqa: N818 -- named by the reason
    """The name or id is taken."""


class Refused(NuspaceError):  # noqa: N818 -- named by the reason
    """A rule says no: root, a cycle, no name, not a slug, a value that is not there, another format."""


class Unbuildable(NuspaceError):  # noqa: N818 -- named by the reason
    """A cell has no program: no content, or content that gives none."""
