"""What the tests of ``lang`` and ``cell`` share: an open space, and the spec in plain Python.

- :class:`Cells`: a space on any storage that also tells which keys were read and what a watch heard.
- :class:`Tree`: the same cells as dicts and lists, with walks, paths and selectors by definition.
  Nothing in it is fast or clever, so it can be checked by eye against the spec.
- :func:`grow`: a random space and its ``Tree``.
- :func:`random_parts` and :func:`spell`: a random selector, and one of the many ways to write it.
- :func:`smallest`: what is left of a failing case when nothing more can be taken out.
"""

from __future__ import annotations

import random
import re
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from virtuals import Navigator
from virtuals.codecs import BinaryCodec, NoOpCodec
from virtuals.observers.mem import InMemoryObserver
from virtuals.publishers.mem import InMemoryPublisher
from virtuals.storages.mem import InMemoryStorage
from virtuals.storages.sqlite import SQLiteStorage
from virtuals.tkv.transport import InMemoryTransport

import nu
from nu.core.reactive import ObserverProtocol
from nu.lang import is_null
from nuspace.cell import add, attach, detach, make
from nuspace.lang.selector import Has, Part
from nuspace.store import ROOT, Space, init_space


if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path


__all__ = [
    "BLANK",
    "Cells",
    "Held",
    "Tree",
    "grow",
    "none",
    "open_cells",
    "random_parts",
    "seeded",
    "smallest",
    "spell",
]


#: Seconds a notice may take on a very busy machine. Reached only when something is broken.
PATIENCE = 30


class Held(nu.Shape):
    """What a program under test keeps outside the space."""

    id = nu.StrRef.slot()
    text = nu.StrRef.slot()
    log = nu.ListRef.slot(object)


# --- an open space ---


@dataclass
class Cells:
    """A space to run terms against."""

    ctx: nu.Context
    publisher: InMemoryPublisher
    observer: InMemoryObserver
    #: What ``Held`` is bound to.
    held: dict
    #: Every key asked for, in order. Clear it before what is measured.
    keys: list[tuple]
    #: Every key a scan came by, in order. Stays empty on memory, which has nothing to decode.
    scanned: list[tuple]

    async def run(self, term: nu.Nu) -> Any:
        """Evaluate ``term`` on the event loop."""
        return (await nu.arun(term, self.ctx))[0]

    def run_sync(self, term: nu.Nu) -> Any:
        """Evaluate ``term`` with no event loop."""
        return nu.run(term, self.ctx)[0]

    def made(self, op: Callable, *args: object, **kwargs: object) -> str:
        """Run an op that takes ``into=`` and return the new id. For making ready, so not validated."""
        nu.run(op(*args, into=Held.id, **kwargs), self.ctx, skip_validation=True)
        return self.held["id"]

    def read(self, *at: str) -> list[str]:
        """The cells asked for under ``at``, eg ``"nodes"`` or ``"indexes", "parents"``, each once."""
        rows = [key[1:] for key in self.keys if key[1 : len(at) + 1] == at]
        return list(dict.fromkeys(row[len(at)] for row in rows if len(row) > len(at)))

    async def listen(self, watch: nu.Nu, told: Callable[[str], object]) -> None:
        """Open ``watch`` and hand every notice from now on to ``told``, on another thread."""
        self.settle()
        (await self.run(watch)).bind(told)

    def settle(self) -> None:
        """Return once every notice of what was committed so far is delivered."""
        self.publisher.flush(PATIENCE)
        self.observer.flush(PATIENCE)


@contextmanager
def open_cells(kind: str, tmp_path: Path) -> Iterator[Cells]:
    """An empty space on ``memory`` or ``sqlite``."""
    keys: list[tuple] = []
    scanned: list[tuple] = []
    codec = (NoOpCodec if kind == "memory" else BinaryCodec)()
    encode, decode = codec.encode_key, codec.decode_key

    def encode_key(key: tuple) -> object:
        keys.append(key)
        return encode(key)

    def decode_key(encoded: object) -> tuple:
        scanned.append(decode(encoded))
        return scanned[-1]

    codec.encode_key, codec.decode_key = encode_key, decode_key
    transport = InMemoryTransport()
    with InMemoryPublisher(transport=transport) as pub, InMemoryObserver(transport) as obs:
        stack = {"codec": codec, "publisher": pub}
        if kind == "sqlite":
            storage = SQLiteStorage(path=str(tmp_path / "space.db"), **stack)
        else:
            storage = InMemoryStorage(**stack)
        with storage:
            ctx = nu.Context().bind(Navigator, Navigator(storage), Space)
            ctx = ctx.bind(ObserverProtocol, obs).bind(dict, held := {}, Held)
            cells = Cells(ctx, pub, obs, held, keys, scanned)
            cells.run_sync(init_space())
            yield cells


# --- the spec, by brute force ---


@dataclass
class Tree:
    """Nodes and entries as plain data."""

    #: By id: its name or ``None``, its class, its attributes.
    nodes: dict[str, tuple[str | None, list, dict]]
    #: By id: the ids of its children, in order.
    kids: dict[str, list[str]]

    def parent(self, id: str) -> str | None:
        return next((above for above, kids in self.kids.items() if id in kids), None)

    def ancestors(self, id: str) -> list[str]:
        above = self.parent(id)
        return [] if above is None else [above, *self.ancestors(above)]

    def below(self, id: str) -> list[str]:
        return [found for kid in self.kids[id] for found in (kid, *self.below(kid))]

    def siblings(self, id: str) -> list[str]:
        above = self.parent(id)
        return [] if above is None else [kid for kid in self.kids[above] if kid != id]

    def path(self, id: str) -> str | None:
        *line, top = [id, *self.ancestors(id)]
        return "/" + "/".join(self.nodes[at][0] for at in line[::-1]) if top == ROOT else None

    def follow(self, start: str, path: str) -> str | None:
        """Where a valid ``path`` leads to from ``start``."""
        at: str | None = ROOT if path.startswith("/") else start
        for step in path.removeprefix("/").split("/"):
            if at is not None and step == "..":
                at = self.parent(at)
            elif at is not None and step not in (".", ""):
                at = next((kid for kid in self.kids[at] if self.nodes[kid][0] == step), None)
        return at

    def _has(self, id: str, test: Has) -> bool:
        name, cls, attributes = self.nodes[id]
        what = {k: [_text(v)] for k, v in attributes.items()}
        what |= {"id": [id], "class": cls, "name": [] if name is None else [name]}
        texts = what.get(test.name, [])
        return bool(texts) if test.value is None else test.value in texts

    def _last(self, parts: tuple[Part, ...], first: set[str], within: set[str]) -> set[str]:
        """The cells of ``within`` the last part can be, when the first can be one of ``first``."""
        found = first
        for n, part in enumerate(parts):
            if n:
                joined = self.kids.get if part.direct else self.below
                found = {below for at in found for below in joined(at)}
            found = {id for id in found & within if all(self._has(id, t) for t in part.tests)}
        return found

    def select(self, start: str, parts: tuple[Part, ...]) -> list[str]:
        """What the selector finds from ``start``."""
        below = self.below(start)
        first = self.kids[start] if parts[0].direct else below
        found = self._last(parts, set(first), set(below))
        return [id for id in below if id in found]

    def matches(self, id: str, parts: tuple[Part, ...]) -> bool:
        """Whether ``id`` alone is what the selector describes."""
        every = set(self.nodes)
        return not parts[0].direct and id in self._last(parts, every, every)

    def __str__(self) -> str:
        def line(id: str, depth: int) -> list[str]:
            name, cls, attributes = self.nodes[id]
            own = f"{'  ' * depth}{name or '(no name)'} #{id} {cls or ''} {attributes or ''}"
            return [own, *(row for kid in self.kids[id] for row in line(kid, depth + 1))]

        tops = [id for id in self.nodes if self.parent(id) is None]
        return "\n".join(row for top in tops for row in line(top, 0))


def _text(value: object) -> str:
    return str(value).lower() if isinstance(value, bool) else str(value)


# --- random cases ---


#: What counts as whitespace in a selector.
BLANK = " \t\r\n\f"

SLUG = re.compile("[A-Za-z0-9_-]+")

NAMES = ("a", "b", "c", "cls")
CLASSES = ("web", "a", "x-1")
ATTRIBUTES = ("n", "a", "cls", "Id")
VALUES = ("a", "3", 3, 3.0, True, False, "true", "", 'a "b" \\', "x > .y", " pad ", "a]b", "é", -1)


def seeded(seed: int) -> random.Random:
    """The same rolls on every run."""
    return random.Random(seed)  # noqa: S311


def grow(cells: Cells, rng: random.Random, size: int) -> Tree:
    """Make about ``size`` random cells, some moved, some detached, and return them as a ``Tree``."""
    tree = Tree({ROOT: (None, [], {})}, {ROOT: []})

    def free(parent: str, id: str | None = None) -> list[str]:
        taken = {tree.nodes[kid][0] for kid in tree.kids[parent] if kid != id}
        return [name for name in NAMES if name not in taken]

    for _ in range(size):
        parent, first = rng.choice(list(tree.nodes)), rng.random() < 0.3
        if rng.random() < 0.05 or not free(parent):
            id, node = cells.made(make), (None, [], {})
        else:
            name = rng.choice(free(parent))
            cls = [c for c in CLASSES if rng.random() < 0.4]
            attributes = {a: rng.choice(VALUES) for a in ATTRIBUTES if rng.random() < 0.4}
            node = (name, cls, attributes)
            id = cells.made(add, parent, name, cls=cls, attributes=attributes, first=first)
            tree.kids[parent].insert(0 if first else len(tree.kids[parent]), id)
        tree.nodes[id], tree.kids[id] = node, []
    for _ in range(size // 3):
        id, parent = rng.choice(list(tree.nodes)), rng.choice(list(tree.nodes))
        name, away = tree.nodes[id][0], rng.random() < 0.3
        if id == ROOT or name is None:
            continue
        if not away and (name not in free(parent, id) or id in (parent, *tree.ancestors(parent))):
            continue
        cells.run_sync(detach(id) if away else attach(id, parent))
        for kids in tree.kids.values():
            if id in kids:
                kids.remove(id)
        if not away:
            tree.kids[parent].append(id)
    return tree


def random_parts(
    rng: random.Random, ids: tuple[str, ...], values: Callable[[], str] | None = None
) -> tuple[Part, ...]:
    """The parts of a random selector. ``values`` makes the value of an attribute."""

    def test() -> Has:
        kind = rng.choice(("name", "name", "class", "class", "id", "", "", ""))
        slugs = {"name": NAMES, "class": CLASSES, "id": ids}
        name = kind or rng.choice(ATTRIBUTES)
        if rng.random() < 0.25:
            return Has(name)
        if kind:
            return Has(name, rng.choice(slugs[kind]))
        return Has(name, values() if values else _text(rng.choice(VALUES)))

    def part() -> Part:
        tests = tuple(test() for _ in range(rng.choice((0, 0, 1, 1, 1, 1, 2, 3))))
        return Part(tests, rng.random() < 0.4)

    return tuple(part() for _ in range(rng.choice((1, 1, 2, 2, 3, 4))))


def spell(rng: random.Random, parts: tuple[Part, ...]) -> str:
    """One of the ways to write ``parts``, picked at random."""

    def blanks(least: int = 0) -> str:
        return "".join(rng.choice(BLANK) for _ in range(max(least, rng.choice((0, 0, 1, 2)))))

    def value(text: str) -> str:
        edges = BLANK + '"'
        bare = text and "]" not in text and text[0] not in edges and text[-1] not in edges
        if bare and rng.random() < 0.6:
            return text
        return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'

    def test(has: Has, first: bool) -> str:
        short = {"name": "", "class": ".", "id": "#"}.get(has.name)
        if short is not None and (short or first) and SLUG.fullmatch(has.value or ""):
            if rng.random() < 0.6:
                return short + has.value
        rest = "" if has.value is None else f"={blanks()}{value(has.value)}{blanks()}"
        return f"[{blanks()}{has.name}{blanks()}{rest}]"

    text = blanks()
    for n, part in enumerate(parts):
        if part.direct:
            text += blanks() + ">" + blanks()
        elif n:
            text += blanks(least=1)
        tests = "".join(test(has, not i) for i, has in enumerate(part.tests))
        # ``*`` may stand before any tests but a name, and has to when there are none.
        star = tests[:1] in ("", "#", ".", "[") and (not tests or rng.random() < 0.2)
        text += "*" * star + tests
    return text + blanks()


def smallest(case: Any, fails: Callable[[Any], bool]) -> Any:
    """``case``, a text or a tuple, with one item after another left out for as long as it fails."""
    n = 0
    while n < len(case):
        less = case[:n] + case[n + 1 :]
        if less and fails(less):
            case, n = less, 0
        else:
            n += 1
    return case


def none(value: object) -> object:
    """``value``, with ``None`` for a NULL."""
    return None if is_null(value) else value
