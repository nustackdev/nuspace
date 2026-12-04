"""The home indexer: counts the planes and cells added to the space, by day, for Home to read.

A service plane under root named :data:`NAME` (its id minted), made by
its install tree where missing (:mod:`nuspace.web.planes`). It is system
(remove refuses it), dot-named so the sidebar hides it, and runs its one
cell in one process. One reaction wakes it, on any node added. Runs
never do.

The web driver also asks for one run at every open (:func:`wake`), so
Home never waits for an add. Each run is one catch up pass, then it ends:
nothing stays resident. The
pass walks ``Space.nodes`` in key order past its two cursors, one over
the plane ids, one over the cell ids. Minted ids are time ordered
(``p_<12 hex ms>_...``, ``c_...``, see
:func:`~nuspace.utils.interactions.mint_ordered_id`), so within each prefix
key order is creation order and each range reads as a creation log.
Root's id carries no prefix and is skipped.

Counts are created only: a removed row still counts, a restore adds
nothing. System planes are not counted (home, search and settings have
minted ids), nor are the cells whose canonical plane is system (the
reactions plane's cells are reactions, the indexer's own among them). Misses are
accepted, this feeds a status page: a row added mid run waits for the next
add, and an id minted long before its row landed sorts behind the cursor.

State, in its plane's state (:class:`Index`, via :func:`index`); only indexer runs write it, except :func:`ensure` keeping
the reaction ids:

- ``calendar[day]``: ``{planes, cells}`` added that day, ``day`` the
  ``YYYY-MM-DD`` local date of ``created_at``;
- ``cursor``: ``{plane, cell}``, the last ids read, ``""`` before the first
  pass (Home shows "counting" while ``cursor.cell == ""``);
- ``totals``: ``{planes, cells}`` summed over the calendar on every page, so
  they never drift from it; ``from_specs`` the planes made from a spec;
  ``specs`` the plane specs installed;
- ``reactions``: ``{nodes}``, the reaction's id, kept so ensure adds it once.

Each page is one ``nuspace.atomic``: Space read from a snapshot, one State
commit holding the calendar, the cursors and the totals. A crash before the
commit reads the page again; after it, the page is done. Nothing is
counted twice.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv
from nuspace.ops.brackets import atomic
from nuspace.places import at
from nuspace.shapes import Space
from nuspace.system import plane_named, reactions
from nuspace.utils.tree import parent_of
from nustd.datetime import date


if TYPE_CHECKING:
    from collections.abc import Callable


__all__ = [
    "CELLS",
    "ICON",
    "NAME",
    "NODES_ADDED",
    "PAGE",
    "PATH",
    "PROG",
    "Cursor",
    "Day",
    "Index",
    "Reactions",
    "Totals",
    "catch_up",
    "ensure_reactions",
    "index",
    "out",
    "specs_installed",
    "step",
    "wake",
]


#: The plane's name under root; code finds it by this. Dot-named: the sidebar hides it.
NAME = ".home-indexer"

#: Where its install tree puts it.
PATH = "/" + NAME

#: Its icon.
ICON = ""

#: The cell's prog: a shim, the code is here.
PROG = """\
from nuspace.web.home.indexer import out
"""

#: The plane's cells, as ``(name, source)``.
CELLS = (("main", PROG),)

#: The most keys one page reads from each dict.
PAGE = 1000

#: The prefix of a minted plane id and of a minted cell id.
PLANE_PREFIX = "p_"
CELL_PREFIX = "c_"

#: The reaction's change, as source (``Space`` is in a reaction's scope): a node added.
NODES_ADDED = "Space.nodes.on_children_change()"


class Day(nu.Shape):
    """One day of the calendar: the planes and cells added that day."""

    planes = nustd.kv.IntRef.slot()
    cells = nustd.kv.IntRef.slot()


class Cursor(nu.Shape):
    """The last plane id and cell id a pass read, ``""`` (or absent) before the first."""

    plane = nustd.kv.StrRef.slot()
    cell = nustd.kv.StrRef.slot()


class Totals(nu.Shape):
    """The counts Home shows.

    ``planes`` and ``cells`` are sums over the calendar, written with it.
    ``from_specs`` counts planes made from a spec. ``specs`` is how many
    plane specs are installed, as the indexer's process sees the registry.
    """

    planes = nustd.kv.IntRef.slot()
    cells = nustd.kv.IntRef.slot()
    from_specs = nustd.kv.IntRef.slot()
    specs = nustd.kv.IntRef.slot()


class Reactions(nu.Shape):
    """The id of the reaction that wakes the indexer."""

    nodes = nustd.kv.StrRef.slot()


class Index(nu.Shape):
    """The indexer's state, in its plane's state. See the module."""

    calendar = nustd.kv.DictRef.slot(Day)
    cursor = nustd.kv.ShapeRef.slot(Cursor)
    totals = nustd.kv.ShapeRef.slot(Totals)
    reactions = nustd.kv.ShapeRef.slot(Reactions)


def index(*, here: bool = False) -> Index:
    """The indexer's state, found by path: one name read. ``here``: the running plane's, no read.

    ``here`` is for the indexer's own pass; every other caller finds the plane by path.
    """
    return (at("..") if here else at(PATH)).state(Index)


def specs_installed() -> int:
    """How many plane specs the installed packages register, read in this process."""
    from nuspace.specs.registry import _installed

    return len(_installed().registry.planes)


# --- The pass ---------------------------------------------------------------------------


def _after(rows: nu.Nu, cursor: nu.Str, prefix: str, limit: int) -> nu.List:
    """Up to ``limit`` minted ids of ``rows`` past ``cursor``, in key order.

    Minted ids share a prefix and sort together, so the page starts at the
    prefix when there is no cursor yet, and anything past the minted range
    (a fixed id) is dropped.
    """
    start = nu.Str(nu.If(cursor == "", prefix, cursor))
    page = rows.keys(after=start, limit=limit)
    return page.iter().filter(lambda k: nu.Str(k).startswith(prefix)).to_list()


def _day(stamp: nu.Nu) -> nu.Str:
    """The local date of a ``created_at`` stamp, ``YYYY-MM-DD``."""
    return date.from_timestamp(stamp).isoformat()


def _days(rows: nu.Nu, ids: nu.List, counted) -> nu.List:  # noqa: ANN001
    """The created day of each id ``counted`` keeps, one entry per id."""
    kept = ids.iter().filter(lambda i: counted(nu.Str(i)))
    return kept.map(lambda i: _day(rows[nu.Str(i)].created_at)).to_list()


def _plane_counted(p: nu.Str) -> nu.Bool:
    row = Space.nodes[p]
    return row.created_at.exists().and_(row.system.fallback(False).not_())


def _cell_counted(c: nu.Str) -> nu.Bool:
    row = Space.nodes[c]
    on_system = Space.nodes[parent_of(c)].system.fallback(False)
    return row.created_at.exists().and_(on_system.not_())


def _from_spec(p: nu.Str) -> nu.Bool:
    return Space.nodes[p].spec.fallback("") != ""


def _add(days: nu.List, field: str) -> nu.Nu:
    """Each distinct day of ``days`` gets its count of entries added to ``calendar[day].<field>``."""
    calendar = index(here=True).calendar

    def one(at_: nu.Nu) -> nu.Nu:
        slot = getattr(calendar[nu.Str(at_)], field)
        return slot.set(slot.fallback(0) + days.count(nu.Str(at_)))

    return nu.ForEachDo(days.iter().unique(), one)


def _summed(field: str) -> nu.Int:
    """``field`` summed over every day of the calendar. O(days)."""
    calendar = index(here=True).calendar
    days = nu.List(nu.If(calendar.exists(), nu.list(calendar.keys()), []))
    return nu.Int(days.iter().map(lambda d: getattr(calendar[nu.Str(d)], field).fallback(0)).sum())


def _set_if_changed(slot: nu.Nu, value: nu.Nu) -> nu.Nu:
    return nu.let(lambda v: nu.IfDo(slot.fallback(-1) != v, slot.set(v)), v=value)


def step(*, specs: int = 0, limit: int = PAGE) -> nu.Nu:
    """One page of the pass: a bare term, the caller brackets it in one ``atomic``.

    Reads up to ``limit`` plane ids and ``limit`` cell ids past the cursors,
    adds each one to its created day, moves the cursors to the last ids
    read, then writes the totals summed over the calendar where they moved.

    Args:
        specs: What ``totals.specs`` is set to.
        limit: The most keys read from each dict.
    """
    state = index(here=True)
    cursor = state.cursor
    totals = state.totals

    def counted(ps: nu.Nu, cs: nu.Nu) -> nu.Nu:
        planes, cells = nu.List(ps), nu.List(cs)
        from_specs = planes.iter().filter(lambda p: _from_spec(nu.Str(p))).count()
        add = (
            nu.let(
                lambda d: _add(nu.List(d), "planes"), d=_days(Space.nodes, planes, _plane_counted)
            )
            >> nu.let(
                lambda d: _add(nu.List(d), "cells"), d=_days(Space.nodes, cells, _cell_counted)
            )
            >> nu.IfDo(
                from_specs > 0, totals.from_specs.set(totals.from_specs.fallback(0) + from_specs)
            )
        )
        moved = nu.IfDo(
            planes.len() > 0, cursor.plane.set(nu.Str(planes.iter().last()))
        ) >> nu.IfDo(cells.len() > 0, cursor.cell.set(nu.Str(cells.iter().last())))
        sums = (
            _set_if_changed(totals.planes, _summed("planes"))
            >> _set_if_changed(totals.cells, _summed("cells"))
            >> _set_if_changed(totals.specs, nu.Int(specs))
        )
        return add >> moved >> sums

    plane_page = _after(Space.nodes, cursor.plane.fallback(""), PLANE_PREFIX, limit)
    cell_page = _after(Space.nodes, cursor.cell.fallback(""), CELL_PREFIX, limit)
    return nu.let(lambda ps: nu.let(lambda cs: counted(ps, cs), cs=cell_page), ps=plane_page)


def _pending() -> nu.Bool:
    """Whether any minted plane or cell id lies past the cursors: two one key reads."""
    cursor = index(here=True).cursor
    planes = _after(Space.nodes, cursor.plane.fallback(""), PLANE_PREFIX, 1)
    cells = _after(Space.nodes, cursor.cell.fallback(""), CELL_PREFIX, 1)
    return (planes.len() > 0).or_(cells.len() > 0)


def catch_up(*, specs: int = 0, limit: int = PAGE) -> nu.Nu:
    """The whole pass: one atomic :func:`step` per page while anything lies past the cursors.

    The first run is the same pass from empty cursors. A crash between
    pages resumes at the cursor. The last page always writes ``totals``, so
    a space with nothing minted still reads ``0`` once a pass ran.

    Args:
        specs: What ``totals.specs`` is set to.
        limit: The most keys a page reads from each dict.
    """
    page = atomic(step(specs=specs, limit=limit))
    return page >> nu.WhileDo(atomic(_pending()), page)


def out() -> nu.Nu:
    """The indexer cell's program: one catch up pass, then the run ends."""
    return catch_up(specs=specs_installed())


# --- Made by its install tree -------------------------------------------------------------------


def _mine(body: Callable[[nu.Str], nu.Nu]) -> nu.Nu:
    """``body`` given the indexer's plane id, read by name once, in its own snapshot."""
    return nu.let(lambda plane: body(nu.Str(plane)), plane=atomic(plane_named(NAME)))


def _kept(slot: nu.Nu, change: str, plane: nu.Str) -> nu.Nu:
    """A reaction on ``change`` running the indexer, added only when ``slot`` keeps no id yet."""
    added = reactions.add(change, plane, into=slot)
    return nu.IfDo(atomic(slot.fallback("") == ""), added)


def ensure_reactions() -> nu.Nu:
    """The reaction that wakes the indexer, added once, its id kept in ``Index.reactions``.

    Only once the reactions plane is there (its install tree), as it is in
    every open; a store without it gets none. A wrapper, bare: a few
    commits when added, one read when kept.
    """
    kept = index().reactions
    adds = _mine(lambda p: _kept(kept.nodes, NODES_ADDED, p))
    there = (plane_named(reactions.NAME) != "").and_(plane_named(NAME) != "")
    return nu.IfDo(atomic(there), adds)


def wake() -> nu.Nu:
    """One indexer run asked for at open, the way its planes reaction asks: ``reactions.up_plane``.

    Recorded ``by`` that reaction, and skipped while the run it asked for
    last is live, as a reaction's own wake is. The pass goes on from the
    cursor, so it is cheap, and it catches what landed mid run or while the
    space was closed. Nothing before :func:`ensure_reactions` kept the id.
    Run it only where a kernel will run the record (the web driver at open).
    """
    kept = atomic(index().reactions.nodes.fallback(""))

    def asked(reaction: nu.Nu) -> nu.Nu:
        r = nu.Str(reaction)
        return nu.IfDo(r != "", _mine(lambda p: reactions.up_plane(p, r)))

    return nu.let(asked, reaction=kept)
