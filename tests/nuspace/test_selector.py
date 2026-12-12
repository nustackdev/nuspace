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
from nuspace.space.local.session import (
    ADDRESS,
    ADDRESS_KEY,
    ADDRESS_RETRY,
    NO_WEB,
    address,
    web_selectors,
)
from nuspace.web.tab.selectors import SELECTOR, OffTab, OnTab, selectors
from nustd.redis import client
from nustd.redis.server.resources import socket_path_at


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
        [web_selectors("unix:///tmp/none.sock", "/tmp/up")],
        {".t": Tagged(), ".m": (Mark("m"),), ".f": lambda cell, env: ()},
    )
    back = wire.loads(wire.dumps(Selectors(pairs)))
    assert [c for c, _ in back.pairs] == ["web", "*", "t", "m", "f"]
    assert isinstance(back.pairs[0][1], OnTab)
    assert isinstance(back.pairs[1][1], OffTab)


# --- The web device's entry ---------------------------------------------------------------


def test_the_web_device_declares_its_entry_as_data():
    held = selectors(lambda: "127.0.0.1:9", "/tmp/up")
    assert list(held) == [SELECTOR, EVERY] == [".web", "*"]
    assert isinstance(held[".web"], OnTab)
    assert isinstance(held["*"], OffTab)


@pytest.mark.parametrize("env", [{}, {"other": {"sid": "t1"}}, {"web": {}}, {"web": {"sid": ""}}])
def test_the_web_entry_gives_nothing_for_a_run_with_no_tab(env):
    assert OnTab("127.0.0.1:9")(CELL, env) == ()


def test_the_web_entry_builds_a_fresh_transform_at_every_load():
    entry = OnTab(address(), "/tmp/up", around=client.connect(ADDRESS, "unix:///tmp/r.sock"))
    env = {"web": {"sid": "tab-7", "slot": "x"}}
    (first,) = entry(CELL, env)
    assert isinstance(first(nu.Literal(1)), nu.With)
    (second,) = entry(CELL, env)
    assert first is not second


def test_the_web_entry_loads_without_asking_where_web_is(tmp_path):
    """The address is a term in the transform, read when the cell's session opens, not at load."""
    entry = web_selectors(f"unix://{tmp_path / 'none.sock'}", "/tmp/up")[".web"]
    assert len(entry(CELL, {"web": {"sid": "t1"}})) == 1


def test_the_web_entry_pickles_with_its_address_term_and_uploads():
    entry = wire.loads(wire.dumps(web_selectors("unix:///tmp/r.sock", "/tmp/up")[".web"]))
    assert isinstance(entry.address, nu.Nu)
    assert isinstance(entry.around, nu.Nu)
    assert entry.uploads == "/tmp/up"


#: A client to the test's own redis, standing in for web's.
_WEB = client.RedisRef("test.web.addr")


async def test_the_address_term_reads_the_key_web_sets(tmp_path):
    data = tmp_path / "redis"
    url = f"unix://{socket_path_at(data)}"
    seen: list[object] = []
    look = nu.host(
        lambda value, _step: seen.append(value),
        name="LookWebAddress",
        base=nu.lang.ScalarAction,
        mutates=frozenset({0}),
    )
    reads = client.connect(ADDRESS, url, body=look(address(), 2))
    term = client.local(
        _WEB,
        str(data),
        body=_WEB.set(ADDRESS_KEY, "127.0.0.1:9") >> reads >> _WEB.delete(ADDRESS_KEY),
    )
    await nu.arun(term)
    assert seen == ["127.0.0.1:9"]


async def test_the_address_term_raises_when_no_web_set_it(tmp_path):
    data = tmp_path / "redis"
    url = f"unix://{socket_path_at(data)}"
    reads = client.connect(ADDRESS, url, body=address())
    with pytest.raises(ConnectionError, match=NO_WEB):
        await nu.arun(client.local(_WEB, str(data), body=reads))


def _looked(seen: list[object]) -> nu.Nu:
    return nu.host(
        lambda value, _step: seen.append(value),
        name="LookWebAddress",
        base=nu.lang.ScalarAction,
        mutates=frozenset({0}),
    )


async def test_the_kernels_entry_finds_a_key_web_sets_a_moment_later(tmp_path):
    """A notification server started again is empty until web's next look sets its key: the entry looks again."""
    data = tmp_path / "redis"
    url = f"unix://{socket_path_at(data)}"
    seen: list[object] = []
    entry = web_selectors(url, "/tmp/up")[".web"]
    reads = client.connect(ADDRESS, url, body=_looked(seen)(entry.address, 2))
    late = nu.Delay(ADDRESS_RETRY / 2) >> _WEB.set(ADDRESS_KEY, "127.0.0.1:9")
    body = nu.ParallelAsync(reads, late) >> _WEB.delete(ADDRESS_KEY)
    await nu.arun(client.local(_WEB, str(data), body=body))
    assert seen == ["127.0.0.1:9"]


async def test_the_kernels_entry_finds_the_address_once_the_server_is_back(tmp_path):
    """No server at the first look (its keeper is starting it again): the entry looks again, and reads it."""
    data = tmp_path / "redis"
    url = f"unix://{socket_path_at(data)}"
    seen: list[object] = []
    entry = web_selectors(url, "/tmp/up")[".web"]
    reads = client.connect(ADDRESS, url, body=_looked(seen)(entry.address, 2))
    held = _WEB.set(ADDRESS_KEY, "127.0.0.1:9") >> nu.Delay(4 * ADDRESS_RETRY)
    back = nu.Delay(ADDRESS_RETRY / 2) >> client.local(_WEB, str(data), body=held)
    await nu.arun(nu.ParallelAsync(reads, back))
    assert seen == ["127.0.0.1:9"]


async def test_the_address_term_raises_after_its_last_look(tmp_path):
    data = tmp_path / "redis"
    url = f"unix://{socket_path_at(data)}"
    reads = client.connect(ADDRESS, url, body=address(tries=2))
    with pytest.raises(ConnectionError, match=NO_WEB):
        await nu.arun(client.local(_WEB, str(data), body=reads))
