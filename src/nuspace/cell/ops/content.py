"""``set_content``: which Spec a cell holds, in which version and with what args."""

from __future__ import annotations

import nu
import nustd.kv as kv
from nuspace.cell.walk import known
from nuspace.store import Space

from .rules import Args, SpecArgs, SpecId, SpecVersion, given


__all__ = ["fill", "set_content"]


def fill(cell: nu.Ref) -> nu.Nu:
    """Give ``cell`` the content in ``Args``, and list it under that Spec and no other."""
    held, by_spec, spec = Space.content[cell], Space.indexes.by_spec, SpecId(Args.spec)
    leave = nu.IfDo(held.spec.exists(), by_spec[held.spec].ids.del_item(cell))
    enter = by_spec[spec].ids.set_item(cell, True)
    return (
        nu.IfDo(held.spec.fallback("") != spec, leave >> enter)
        >> held.spec.set(spec)
        >> held.version.set(SpecVersion(Args.version))
        >> held.args.set(SpecArgs(Args.args))
    )


def set_content(
    cell: nu.StrArg, spec: nu.StrArg, version: nu.StrArg, args: nu.StrArg = ""
) -> nu.Nu:
    """Give a cell its content: a Spec, a version of it and args. Replaces what it had.

    Only written down. Whether there is such a Spec, and what the args say, is
    not looked at, so its package doesn't have to be installed.

    Args:
        cell: The cell.
        spec: The id of the Spec, ``<package>.<name>``.
        version: The version of the Spec, a text.
        args: Python source that sets ``args`` to a dict, by parameter of the
            Spec: ``args = {"start": 3}``. Any Python may come before it,
            imports too. ``""`` for no args.

    Raises:
        Missing: No such cell.
        Refused: ``spec`` is not an id, ``version`` not a text or empty, or
            ``args`` not a text.
    """
    values = given(spec=spec, version=version, args=args)
    return kv.atomic(nu.let(Args, fill(Args.cell), cell=known(cell), **values))
