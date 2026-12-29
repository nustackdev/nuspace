"""Who gets a place to draw.

A place is only for the Runs that whoever gives it began itself. The tab gives
one to its Pages, and a Page to its Blocks. Whatever else they run has none.
Rules reach all Runs further down, so each rule asks who began the Run.
"""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

import nu
import nustd.ui as ui
from nucell.run import Here, Run, rules
from nuspace.session import ConnectedSession

from .is_page import is_page
from .refs import BlockRunRef, PageRunRef, PagesRef


if TYPE_CHECKING:
    from collections.abc import Callable

    from nucell.cell import Cell
    from nucell.run.rules.fabric import Rule


__all__ = ["block_rules", "page_rules"]


def _begun_by(run: nu.StrArg) -> nu.Bool:
    """Whether ``run`` began the Run this is in."""
    return nu.Str(nu.Fallback(Run.from_id(Here.run).parent(), "")) == run


def _block_placed(program: nu.Nu, address: str, sid: str, page: str) -> nu.Nu:
    """The Block draws in its BlockRun, whatever address it names."""
    at = nu.List.of(
        nu.Tuple.of("pages", PagesRef._wire_type, {}),
        nu.Tuple.of(page, PageRunRef._wire_type, {}),
        nu.Tuple.of(Here.run, BlockRunRef._wire_type, {}),
    )
    return ConnectedSession(address, sid, at, given=_begun_by(page), body=program)


def _page_placed(program: nu.Nu, address: str, sid: str, tab: str) -> nu.Nu:
    """The Page draws at :func:`~.refs.here`, and gives its Blocks their places."""
    given = _begun_by(tab)
    placed = rules(nu.If(given, block_rules(address, sid, Here.run), []), body=program)
    return ConnectedSession(address, sid, given=given, body=placed)


def _placing(given: Callable[[Cell], nu.Bool], transform: nu.Transform) -> list[Rule]:
    """Take the window from every Run, and hand it to those of Cells that fit ``given`` as ``transform`` does."""
    return [
        (lambda cell: True, partial(nu.Unbind, ui.Session)),
        (given, transform),
    ]


@nu.host
def _PageRules(address: str, sid: str, tab: str) -> list[Rule]:  # noqa: N802
    return _placing(is_page, partial(_page_placed, address=address, sid=sid, tab=tab))


@nu.host
def _BlockRules(address: str, sid: str, page: str) -> list[Rule]:  # noqa: N802
    return _placing(
        lambda cell: cell.cls.contains("block"),
        partial(_block_placed, address=address, sid=sid, page=page),
    )


def page_rules(address: nu.StrArg, sid: nu.StrArg, tab: nu.StrArg) -> nu.List:
    """The rules a tab runs its Pages under.

    Args:
        address: Where the :class:`~nuspace.session.SessionPipe` listens.
        sid: The id of the window's connection.
        tab: The Run that gives the places.
    """
    return nu.List(_PageRules(address, sid, tab))


def block_rules(address: nu.StrArg, sid: nu.StrArg, page: nu.StrArg) -> nu.List:
    """The rules a Page runs its Blocks under. :func:`page_rules` puts them around it.

    Args:
        address: As for :func:`page_rules`.
        sid: As for :func:`page_rules`.
        page: The Run that gives the places.
    """
    return nu.List(_BlockRules(address, sid, page))
