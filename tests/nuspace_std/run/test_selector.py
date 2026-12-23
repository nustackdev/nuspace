"""Selectors as data: the syntax, the order ``load`` applies them in, the web device's ``.web`` and ``*`` entries.

What a selector does to a running cell (classes, env inheritance, headless
``.web`` cells, a move above a run) is tested against a real kernel in
``test_kernel.py``.
"""

from __future__ import annotations

import pytest
from _support.kernel_selectors import Mark, Tagged

import nu
from nu.lang import wire
from nuspace.cell import Cell
from nuspace.selector import EVERY, Selectors, class_of, ordered, selected
from nuspace.space.local import drivers
from nuspace.web.tab.selectors import SELECTOR, OffTab, OnTab, selectors


CELL = Cell.from_entry(["root", "p1", "c1"])


def _same(term: nu.Nu) -> nu.Nu:
    return term


def _twice(term: nu.Nu) -> nu.Nu:
    return term >> term


# --- Syntax --------------------------------------------------------------------------------


def test_a_selector_names_one_class():
    assert class_of(".web") == "web"
    assert class_of(".my-class_2") == "my-class_2"


def test_the_universal_selector_names_every_node():
    assert class_of("*") == EVERY == "*"
    held = Selectors(ordered((), {".x": (_same,), "*": (_twice,)}))
    assert held.matching(["x"], CELL, {}) == (_same, _twice)
    assert held.matching([], CELL, {}) == (_twice,)
    assert held.matching(["other"], CELL, {}) == (_twice,)


@pytest.mark.parametrize(
    "selector",
    ["web", "", ".", "~c1", "#web", ".a.b", ".a b", "home.web", "research > .web", "\\.init"],
)
def test_any_other_selector_raises_for_now(selector):
    with pytest.raises(ValueError, match="one class only"):
        class_of(selector)


# --- Entries -------------------------------------------------------------------------------


def test_ordered_refuses_a_bad_selector_or_an_entry_of_the_wrong_kind():
    with pytest.raises(ValueError, match="one class only"):
        ordered((), {"web": (_same,)})
    with pytest.raises(TypeError, match="tuple of transforms or a function"):
        ordered((), {".web": "nope"})
    with pytest.raises(TypeError, match="tuple of transforms or a function"):
        ordered((), {".web": (_same, "nope")})


def test_local_refuses_bad_selectors_at_build():
    with pytest.raises(ValueError, match="one class only"):
        drivers.kernel("/nowhere", selectors={"gpu": (_same,)})


def test_an_entry_function_is_asked_with_the_cell_and_env():
    asked: list[tuple[Cell, dict]] = []

    def entry(cell: Cell, env: dict) -> tuple[nu.Transform, ...]:
        asked.append((cell, env))
        return (_same,)

    held = Selectors(ordered((), {".x": entry}))
    assert held.matching(["x"], CELL, {"k": 1}) == (_same,)
    assert asked == [(CELL, {"k": 1})]
    assert held.matching(["other"], CELL, {"k": 1}) == ()
    assert len(asked) == 1


def test_an_entry_function_giving_no_transforms_means_no_wrap():
    held = Selectors(ordered((), {".tagged": Tagged()}))
    assert held.matching(["tagged"], CELL, {}) == ()
    (tagged,) = held.matching(["tagged"], CELL, {"tag": "v"})
    assert isinstance(tagged(nu.Literal(1)), nu.Nu)


def test_an_entry_function_giving_something_else_raises_where_it_loads():
    held = Selectors(ordered((), {".x": lambda cell, env: _same}))
    with pytest.raises(TypeError, match="not a tuple of transforms"):
        held.matching(["x"], CELL, {})


# --- Order ---------------------------------------------------------------------------------


def test_devices_come_first_then_the_assembly_in_declared_order():
    d1, d2, a1, a2, a3 = Mark("d1"), Mark("d2"), Mark("a1"), Mark("a2"), Mark("a3")
    pairs = ordered([{".x": (d1,)}, {".y": (d2,)}], {".y": (a1,), ".x": (a2, a3)})
    assert pairs == (("x", (d1,)), ("y", (d2,)), ("y", (a1,)), ("x", (a2, a3)))
    held = Selectors(pairs)
    assert held.matching(["x"], CELL, {}) == (d1, a2, a3)
    assert held.matching(["y", "x"], CELL, {}) == (d1, d2, a1, a2, a3)
    assert held.matching(["z"], CELL, {}) == ()
    assert held.matching([], CELL, {}) == ()


def test_the_first_transform_is_innermost():
    def wrap(name: str) -> nu.Transform:
        return lambda term: nu.Tuple.of(name, term)

    pairs = ordered([{".x": (wrap("inner"),)}], {".x": (wrap("outer"),)})
    program = nu.MNu.of(nu.Literal(1)).transform(selected(["x"], ["root", "c"], nu.Dict({})))
    out, _ = nu.run(program.compile().eval(), nu.Context().bind(Selectors, Selectors(pairs)))
    assert out == ("outer", ("inner", 1))


def test_with_no_selectors_bound_the_program_runs_as_constructed():
    program = nu.MNu.of(nu.Int(6) * 7).transform(selected(["x"], ["root", "c"], nu.Dict({})))
    assert nu.run(program.compile().eval())[0] == 42


def test_selectors_pickle_to_reach_every_carrier():
    pairs = ordered(
        [selectors("/tmp/up")],
        {".t": Tagged(), ".m": (Mark("m"),), ".f": lambda cell, env: ()},
    )
    back = wire.loads(wire.dumps(Selectors(pairs)))
    assert [c for c, _ in back.pairs] == ["web", "*", "t", "m", "f"]
    assert isinstance(back.pairs[0][1], OnTab)
    assert isinstance(back.pairs[1][1], OffTab)


# --- The web device's entry ---------------------------------------------------------------


def test_the_web_device_declares_its_entry_as_data():
    held = selectors("/tmp/up")
    assert list(held) == [SELECTOR, EVERY] == [".web", "*"]
    assert isinstance(held[".web"], OnTab)
    assert isinstance(held["*"], OffTab)


@pytest.mark.parametrize("env", [{}, {"other": {"sid": "t1"}}, {"web": {}}, {"web": {"sid": ""}}])
def test_the_web_entry_gives_nothing_for_a_run_with_no_tab(env):
    assert OnTab()(CELL, env) == ()


def test_the_web_entry_builds_a_fresh_transform_at_every_load():
    entry = OnTab("/tmp/up")
    env = {"web": {"sid": "tab-7", "slot": "x", "address": "127.0.0.1:9"}}
    (first,) = entry(CELL, env)
    assert isinstance(first(nu.Literal(1)), nu.Nu)
    (second,) = entry(CELL, env)
    assert first is not second


def test_the_web_entry_loads_without_asking_where_web_is():
    """The address is read off the run's env where the cell runs, not at load: a run naming none loads too."""
    assert len(OnTab("/tmp/up")(CELL, {"web": {"sid": "t1"}})) == 1


def test_the_web_entry_pickles_with_its_uploads():
    entry = wire.loads(wire.dumps(selectors("/tmp/up")[".web"]))
    assert entry.uploads == "/tmp/up"
