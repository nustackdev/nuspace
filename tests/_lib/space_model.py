"""The tree of the spec in plain Python, and what it takes to hold a real space against it.

- :class:`Model`: the structure and the changes, as the spec says them. Slow and simple.
- :func:`check_store`: the rules a store obeys whatever was done to it.
- :class:`Change` and :func:`random_steps`: changes as data, so a run can be played again.
- :func:`play`: the same steps on a real space and on the model, compared after each one.
- :func:`outcomes`: what a run gets to see, by the model alone.
- :func:`shortest`: a failing run, cut down to the steps it needs to fail.
- :func:`run_terms` and :func:`hang`: for tests with several processes. They live
  here because a new process has to import them.
"""

from __future__ import annotations

import copy
import time
from dataclasses import dataclass, field
from importlib.util import find_spec
from pathlib import Path

import cloudpickle
from virtuals import Navigator

import nu
import nustd.kv as kv
from nuspace import cell, store
from nuspace.cell import Cell
from nuspace.errors import Exists, Missing, Refused
from nuspace.lang import is_attribute_name, is_slug
from nuspace.store import ROOT, Space, init_space
from nustd.kv import presets


#: The stores a space is tried on: those that are installed.
STORES = ["memory", "sqlite", *(["lmdb"] if find_spec("lmdb") else [])]


# --- the spec ---


class No(Exception):  # noqa: N818
    """The model refuses. The spec doesn't order its rules, so this holds every one that applies."""

    def __init__(self, *reasons):
        super().__init__(*reasons)
        self.reasons = set(reasons)


class Model:
    """Nodes, and the ids under each one in order. A change checks everything, then writes."""

    def __init__(self):
        self.nodes, self.children, self.content = {}, {}, {}
        self._new(ROOT)

    def _new(self, id):
        self.nodes[id] = {"cls": [], "attributes": {}}
        self.children[id] = []

    def parent(self, cell):
        return next((id for id, below in self.children.items() if cell in below), None)

    def upwards(self, cell):
        """``cell``, its parent, and so on up."""
        return [] if cell is None else [cell, *self.upwards(self.parent(cell))]

    def path(self, cell):
        """The path to ``cell``, ``None`` when it is detached."""
        *line, top = self.upwards(cell)
        names = [self.nodes[id]["name"] for id in reversed(line)]
        return "/" + "/".join(names) if top == ROOT else None

    def _need(self, *cells):
        if any(cell not in self.nodes for cell in cells):
            raise No(Missing)

    def _taken(self, cell, name, parent):
        """Whether another child of ``parent`` has ``name``."""
        others = (self.nodes[id] for id in self.children[parent] if id != cell)
        return any(node["name"] == name for node in others)

    def init_space(self):
        """Nothing: the space is there."""

    def make(self, new):
        self._new(new)

    def add(self, new, parent, name, cls=(), attributes=(), **place):
        self._need(parent, *_sibling(place))
        self._new(new)
        reasons = set()
        for change, args in (
            (self.edit, {"name": name, "cls": list(cls), "attributes": dict(attributes)}),
            (self.attach, {"parent": parent, **place}),
        ):
            try:
                change(new, **args)
            except No as no:
                reasons |= no.reasons
        if reasons:
            raise No(*reasons)

    def attach(self, cell, parent, first=False, **place):
        sibling = _sibling(place)
        self._need(cell, parent, *sibling)
        name, others = self.nodes[cell].get("name"), [c for c in self.children[parent] if c != cell]
        reasons = set()
        if cell == ROOT or name is None or cell in self.upwards(parent):
            reasons.add(Refused)
        if any(id not in others for id in sibling):
            reasons.add(Refused)
        if name is not None and self._taken(cell, name, parent):
            reasons.add(Exists)
        if reasons:
            raise No(*reasons)
        self.detach(cell)
        if first:
            others.insert(0, cell)
        elif sibling:
            others.insert(others.index(*sibling) + ("after" in place), cell)
        else:
            others.append(cell)
        self.children[parent] = others

    def detach(self, cell):
        self._need(cell)
        if cell == ROOT:
            raise No(Refused)
        if (parent := self.parent(cell)) is not None:
            self.children[parent].remove(cell)

    def edit(self, cell, **slots):
        self._need(cell)
        parent, reasons = self.parent(cell), set()
        if "name" in slots:
            name = slots["name"]
            if not (is_slug(name) or (name is None and parent is None)):
                reasons.add(Refused)
            elif parent is not None and self._taken(cell, name, parent):
                reasons.add(Exists)
        if not all(map(is_slug, slots.get("cls", ()))):
            reasons.add(Refused)
        attributes = slots.get("attributes", {})
        if not all(is_attribute_name(n) and _is_value(v) for n, v in attributes.items()):
            reasons.add(Refused)
        if reasons:
            raise No(*reasons)
        self.nodes[cell] |= copy.deepcopy(slots)
        if slots.get("name", "") is None:
            del self.nodes[cell]["name"]

    def set_attribute(self, cell, name, value):
        self._need(cell)
        if not (is_attribute_name(name) and _is_value(value)):
            raise No(Refused)
        self.nodes[cell]["attributes"][name] = value

    def del_attribute(self, cell, name):
        self._need(cell)
        if not is_attribute_name(name):
            raise No(Refused)
        self.nodes[cell]["attributes"].pop(name, None)

    def set_content(self, cell, spec, version, args):
        self._need(cell)
        if (spec, version, args) in NO_CONTENTS:
            raise No(Refused)
        self.content[cell] = {"spec": spec, "version": version, "args": args}


def _sibling(place):
    return [place[side] for side in ("before", "after") if side in place]


def _is_value(value):
    return type(value) in (str, int, float, bool)


# --- the rules of a store ---


def check_store(stored):
    """That nodes, entries and indexes agree and form one tree, detached ones beside it."""
    nodes, indexes = stored["nodes"], stored["indexes"]
    children = {id: list(entry["children"]) for id, entry in stored["entries"].items()}
    placed = [(child, parent) for parent, below in children.items() for child in below]
    parents = dict(placed)
    assert ROOT in nodes
    assert set(children) == set(nodes), "a row of children for each cell, and no other"
    assert all(
        is_in is True for e in stored["entries"].values() for is_in in e["children"].values()
    )
    assert len(parents) == len(placed), "a cell has one entry at most"
    assert set(parents) <= set(nodes), "an entry is for a cell that is there"
    assert ROOT not in parents, "root has no entry"
    assert indexes["parents"] == parents
    assert set(indexes["detached"]) == set(nodes) - set(parents) - {ROOT}
    names = {id: [nodes[child]["name"] for child in below] for id, below in children.items()}
    for below in names.values():
        assert len(set(below)) == len(below), "siblings never share a name"
    assert indexes["by_name"] == {
        id: {"ids": dict(zip(names[id], children[id], strict=True))} for id in nodes
    }
    contents = stored["content"]
    assert set(contents) <= set(nodes), "a content is for a cell that is there"
    listed = {(spec, id) for spec, row in indexes["by_spec"].items() for id in row["ids"]}
    assert listed == {(content["spec"], id) for id, content in contents.items()}
    reached, tops = set(), [ROOT, *indexes["detached"]]
    while tops:
        reached.add(id := tops.pop())
        tops += children[id]
    assert reached == set(nodes), "no cell is its own ancestor"


# --- changes as data ---


#: The arguments that are cells. In a :class:`Change` they are labels: ``root``, ``c1``, ``c2``.
CELLS = ("cell", "parent", "before", "after")


@dataclass(frozen=True)
class Change:
    """One op and its arguments. ``way`` is how it is told about cells: see :func:`_given`."""

    op: str
    args: dict = field(default_factory=dict)
    way: str = "id"

    def on_model(self, model):
        getattr(model, self.op)(**self.args)

    def term(self, model, ids):
        """The op. ``model`` is what the space is like when it runs, ``ids`` what is known now."""
        args = {
            name: _given(value, self.way, model, ids) if name in CELLS else value
            for name, value in self.args.items()
        }
        if "new" in args:
            args["into"] = Labels.ids[args.pop("new")]
        return getattr(store if self.op == "init_space" else cell, self.op)(**args)

    def __repr__(self):
        args = ", ".join(f"{name}={value!r}" for name, value in self.args.items())
        return f"{self.op}({args})"


class Labels(nu.Shape):
    """The ids the space gave out, by label."""

    ids = nu.DictRef.slot(str)


def _given(cell, way, model, ids):
    """The cell with the label ``cell``: as a plain id, a ``Cell`` or a term that reads the id."""
    known = Labels.ids[cell]
    if way == "path" and cell in model.nodes and (path := model.path(cell)):
        return Cell.from_path(path)
    if way == "step" and (parent := model.parent(cell)):
        return Cell.from_id(Labels.ids[parent]).at(model.nodes[cell]["name"])
    if way == "cell":
        return Cell.from_id(known)
    return ids.get(cell, known) if way == "id" else known


NAMES = ("a", "b", "c", "d", "A", "0", "-", "__order__")
CLASSES = ("web", "board", "W", "1")
ATTRIBUTES = ("icon", "size", "Id", "_")
VALUES = ("bot", "", "Notes v1.2", "3", 3, 3.0, -0.0, 10**30, True, False)
NO_NAMES = ("", "a b", "a.b", "..", "a\n", "\u00e9", 5)
NO_VALUES = (None, [1], {"w": 1}, (1,), b"x")
NO_ATTRIBUTES = ("class", "id", "name", "a b", 3)
#: A spec, a version and args.
CONTENTS = (("x.a", "1", ""), ("x.a", "2", "{}"), ("x.b.c", "1", "not looked at"), ("y.a", "1", ""))
NO_CONTENTS = (("x", "1", ""), ("x.", "1", ""), (None, "1", ""), ("x.a", "", ""), ("x.a", "1", 5))


class _Dice:
    """Draws changes that fit a model, with a wrong argument now and then."""

    def __init__(self, random):
        self.random = random
        self.made = 0

    def _one(self, good, bad=()):
        return self.random.choice(bad if bad and self.random.random() < 0.05 else good)

    def _some(self, good, bad):
        return [self._one(good, bad) for _ in range(self.random.randrange(4))]

    def _new(self):
        self.made += 1
        return f"c{self.made}"

    def _place(self, siblings, cells):
        kind = self.random.choice(["last", "last", "first", "before", "after"])
        if kind == "last":
            return {}
        if kind == "first":
            return {"first": self.random.random() < 0.8}
        return {kind: self._one(siblings or cells, cells)}

    def _marks(self):
        marks = {}
        if self.random.random() < 0.5:
            marks["cls"] = self._some(CLASSES, NO_NAMES)
        if self.random.random() < 0.5:
            names = self._some(ATTRIBUTES, NO_ATTRIBUTES)
            marks["attributes"] = {name: self._one(VALUES, NO_VALUES) for name in names}
        return marks

    def change(self, model):
        """One change of a space that is like ``model``."""
        cells = list(model.nodes)
        cell, parent = self._one(cells, ["nowhere"]), self._one(cells, ["nowhere"])
        place = self._place(model.children.get(parent), cells)
        op = self.random.choices(
            [
                "add",
                "attach",
                "edit",
                "set_attribute",
                "detach",
                "del_attribute",
                "make",
                "set_content",
            ],
            [30, 30, 18, 8, 7, 5, 3, 8],
        )[0]
        if op == "add":
            name = self._one(NAMES, NO_NAMES)
            args = {"new": self._new(), "parent": parent, "name": name, **self._marks(), **place}
        elif op == "attach":
            args = {"cell": cell, "parent": parent, **place}
        elif op == "edit":
            name = {"name": self._one((*NAMES, None), NO_NAMES)}
            args = {"cell": cell, **self.random.choice([{}, name]), **self._marks()}
        elif op == "set_attribute":
            name, value = self._one(ATTRIBUTES, NO_ATTRIBUTES), self._one(VALUES, NO_VALUES)
            args = {"cell": cell, "name": name, "value": value}
        elif op == "del_attribute":
            args = {"cell": cell, "name": self._one(ATTRIBUTES, NO_ATTRIBUTES)}
        elif op == "set_content":
            spec, version, args = self._one(CONTENTS, NO_CONTENTS)
            args = {"cell": cell, "spec": spec, "version": version, "args": args}
        else:
            args = {"cell": cell} if op == "detach" else {"new": self._new()}
        return Change(op, args, self.random.choice(["id", "term", "cell", "path", "step"]))


def random_steps(random, count):
    """``count`` steps: a list of changes each, made as one. Most hold one change, some hold more."""
    model, dice, steps = Model(), _Dice(random), []
    for _ in range(count):
        trial, step = copy.deepcopy(model), []
        for _ in range(random.choice([1, 1, 1, 1, 1, 1, 2, 3, 5])):
            step.append(dice.change(trial))
            if _refusal(step[-1], trial):
                break
        else:
            model = trial
        steps.append(step)
        if random.random() < 0.02:
            steps.append([Change("init_space")])
    return steps


def outcomes(steps):
    """What the model says of each change that is reached: pairs of an op and a reason, or ``None``."""
    model, seen = Model(), set()
    for step in steps:
        trial = copy.deepcopy(model)
        for change in step:
            reasons = _refusal(change, trial)
            seen |= {(change.op, reason) for reason in reasons or {None}}
            if reasons:
                break
        else:
            model = trial
    return seen


def _refusal(change, model):
    """Do ``change`` on ``model``. The reasons when it is refused."""
    try:
        change.on_model(model)
    except No as no:
        return no.reasons
    return None


# --- playing them ---


async def play(steps, space):
    """Do ``steps`` on a new space and on the model. Raise ``AssertionError`` where they differ.

    Args:
        steps: Lists of changes. A list is one ``atomic``.
        space: An ``OpenSpace`` on an empty store.
    """
    model, labels = Model(), space.memory
    await space.run(init_space())
    await space.run(Labels.ids.set({ROOT: ROOT}))
    for step in steps:
        trial, terms, reasons = copy.deepcopy(model), [], None
        for change in step:
            terms.append(change.term(trial, labels["ids"]))
            if reasons := _refusal(change, trial):
                break
        try:
            await space.run(terms[0] if len(terms) == 1 else kv.atomic(nu.Sequential(*terms)))
            outcome = None
        except Exception as error:
            outcome = type(error)
            assert reasons, f"{step} raised {error!r}, the model allows it"
        assert outcome in (reasons or {None}), f"{step} gave {outcome}, the model says {reasons}"
        if not reasons:
            model = trial
        _compare(model, await space.stored(), labels["ids"], step)


def _compare(model, stored, ids, step):
    nodes = {ids[label]: node for label, node in model.nodes.items()}
    children = {ids[label]: [ids[c] for c in below] for label, below in model.children.items()}
    # Written out, 3, 3.0 and True differ.
    differ = {
        id for id in nodes | stored["nodes"] if _text(id, nodes) != _text(id, stored["nodes"])
    }
    assert not differ, f"after {step}: the nodes {differ} differ"
    assert {id: entry["children"] for id, entry in stored["entries"].items()} == children, step
    assert stored["content"] == {ids[label]: c for label, c in model.content.items()}, step


def _text(id, nodes):
    node = nodes.get(id)
    return node and repr([node.get("name"), node["cls"], sorted(node["attributes"].items())])


async def shortest(steps, fails):
    """The steps of ``steps`` that are still needed for ``await fails(steps)`` to be true."""
    # What comes after the first failure goes first. Then ever smaller pieces of the rest.
    passing, failing = 0, len(steps)
    while failing - passing > 1:
        middle = (passing + failing) // 2
        if await fails(steps[:middle]):
            failing = middle
        else:
            passing = middle
    steps = steps[:failing]
    size = len(steps)
    while size:
        start = 0
        while start < len(steps):
            fewer = steps[:start] + steps[start + size :]
            if await fails(fewer):
                steps = fewer
            else:
                start += size
        size //= 2
    for at, step in enumerate(steps):
        for change in step:
            less = [other for other in steps[at] if other is not change]
            if less and await fails([*steps[:at], less, *steps[at + 1 :]]):
                steps = [*steps[:at], less, *steps[at + 1 :]]
    return steps


# --- other processes ---


def run_terms(path, terms, together, results):
    """In a process of its own: run each term on the store at ``path``, in step with the others.

    ``terms`` is a list of them, dumped by cloudpickle: pickle can't take an op. Puts a
    list of what each one raised, or ``None``, on ``results``.
    """
    raised = []
    with presets.sqlite_storage(path) as storage:
        ctx = nu.Context().bind(Navigator, Navigator(storage), Space)
        for term in cloudpickle.loads(terms):
            together.wait(60)
            try:
                nu.run(term, ctx)
                raised.append(None)
            except Exception as error:
                raised.append(error)
    results.put(raised)


@nu.host
def hang(flag):
    """Say so by making the file ``flag``, then never come back."""
    Path(flag).touch()
    time.sleep(600)
