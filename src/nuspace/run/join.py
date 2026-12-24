"""``join``: what the source of a program calls at its end, in this process or the one it is built in."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nuspace.errors import Refused
from nuspace.specs import find_spec


if TYPE_CHECKING:
    import nu


__all__ = ["join"]


def join(spec: str, args: dict[str, object]) -> nu.Nu:
    """The program that a Spec gives for these args, values and terms as they are.

    Raises:
        Missing: No such Spec.
        Refused: ``args`` is not a dict.
        TypeError: The body has no such parameter, or needs one that is not given.
        Exception: Whatever the package or the body raises.
    """
    body = find_spec(spec).body
    if not isinstance(args, dict):
        msg = f"args is of type {type(args).__name__}, not a dict"
        raise Refused(msg)
    return body(**args)
