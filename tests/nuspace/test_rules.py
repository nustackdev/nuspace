"""Rules as data: v1 selectors, the order ``load`` applies them in, the web device's ``.web`` rule.

What a rule does to a running cell (classes, env inheritance, headless
``.web`` cells, a move above a run) is tested against a real kernel in
``test_kernel.py``.
"""

from __future__ import annotations

import pickle

import pytest
from _support.kernel_rules import Mark, Tagged

import nu
from nuspace.kernel import Rules, class_of, rule_list
from nuspace.places import Cell
from nuspace.space.local import drivers
from nuspace.space.local.session import AddressFile, web_rules
from nuspace.web.rules import SELECTOR, WebRule, rules


CELL = Cell(("root", "p1", "c1"))


def _same(term: nu.Nu, cell: object, env: object) -> nu.Nu:
    return term


# --- Selectors ----------------------------------------------------------------------------


def test_a_selector_names_one_class():
    assert class_of(".web") == "web"
    assert class_of(".my-class_2") == "my-class_2"


@pytest.mark.parametrize(
    "selector",
    ["web", "", ".", "~c1", "#web", ".a.b", ".a b", "home.web", "research > .web", "\\.init"],
)
def test_any_other_selector_raises_in_v1(selector):
    with pytest.raises(ValueError, match="one class only"):
        class_of(selector)


def test_a_rule_list_refuses_a_bad_selector_or_a_rule_that_is_not_callable():
    with pytest.raises(ValueError, match="one class only"):
        rule_list((), {"web": _same})
    with pytest.raises(TypeError, match="not callable"):
        rule_list((), {".web": "nope"})


def test_local_refuses_bad_rules_at_build():
    with pytest.raises(ValueError, match="one class only"):
        drivers.kernel("/nowhere", rules={"gpu": _same})


# --- Order ---------------------------------------------------------------------------------


def test_devices_come_first_then_the_assembly_in_declared_order():
    d1, d2, a1, a2 = Mark("d1"), Mark("d2"), Mark("a1"), Mark("a2")
    ordered = rule_list([{".x": d1}, {".y": d2}], {".y": a1, ".x": a2})
    assert ordered == (("x", d1), ("y", d2), ("y", a1), ("x", a2))
    held = Rules(ordered)
    assert held.matching(["x"]) == [d1, a2]
    assert held.matching(["y", "x"]) == [d1, d2, a1, a2]
    assert held.matching(["z"]) == []
    assert held.matching([]) == []


def test_apply_puts_the_first_innermost():
    seen: list[str] = []

    class Wrap:
        def __init__(self, name: str) -> None:
            self.name = name

        def __call__(self, term: nu.Nu, cell: Cell, env: dict) -> nu.Nu:
            seen.append(self.name)
            assert (cell, env) == (CELL, {"k": 1})
            return nu.let(lambda _: term, _=nu.Literal(self.name))

    held = Rules(rule_list([{".x": Wrap("inner")}], {".x": Wrap("outer")}))
    term = nu.Literal(1)
    out = held.apply(term, CELL, {"k": 1}, ["x"])
    assert seen == ["inner", "outer"]
    assert out is not term
    assert held.apply(term, CELL, {"k": 1}, ["other"]) is term


def test_rules_pickle_to_reach_every_carrier():
    ordered = rule_list([web_rules("/tmp/none/session.addr", "/tmp/up")], {".t": Tagged()})
    back = pickle.loads(pickle.dumps(Rules(ordered)))  # noqa: S301
    assert [c for c, _ in back.ordered] == ["web", "t"]
    assert isinstance(back.ordered[0][1], WebRule)


# --- The web device's rule ----------------------------------------------------------------


def test_the_web_device_declares_its_rule_as_data():
    held = rules(lambda: "127.0.0.1:9", "/tmp/up")
    assert list(held) == [SELECTOR] == [".web"]
    assert isinstance(held[".web"], WebRule)


@pytest.mark.parametrize("env", [{}, {"other": {"sid": "t1"}}, {"web": {}}, {"web": {"sid": ""}}])
def test_the_web_rule_leaves_a_run_with_no_tab_bare(env):
    asked: list[int] = []

    def address() -> str:
        asked.append(1)
        return "127.0.0.1:9"

    term = nu.Literal(1)
    assert WebRule(address)(term, CELL, env) is term
    assert asked == []


def test_the_web_rule_asks_where_web_is_at_every_load():
    at = ["127.0.0.1:9"]
    rule = WebRule(lambda: at[0], "/tmp/up")
    env = {"web": {"sid": "tab-7", "pane": "x"}}
    first = rule(nu.Literal(1), CELL, env)
    assert isinstance(first, nu.With)
    at[0] = "127.0.0.1:10"
    second = rule(nu.Literal(1), CELL, env)
    assert first is not second


def test_the_web_rule_fails_the_load_when_no_web_says_where_it_is(tmp_path):
    rule = WebRule(AddressFile(tmp_path / "session.addr"))
    with pytest.raises(ConnectionError, match="No web runs on this space"):
        rule(nu.Literal(1), CELL, {"web": {"sid": "t1"}})


def test_the_web_rule_pickles_with_its_address_file_and_uploads(tmp_path):
    rule = pickle.loads(pickle.dumps(WebRule(AddressFile(tmp_path / "a"), "/tmp/up")))  # noqa: S301
    assert (rule.address.path, rule.uploads) == (str(tmp_path / "a"), "/tmp/up")
