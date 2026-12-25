"""``run``: from the content of a cell to its program, evaluated in the one around it."""

from __future__ import annotations

import asyncio
import os
import re
import sys
import threading
import traceback
from pathlib import Path

import pytest
import run_specs
from cell_model import Held
from run_model import content
from run_specs import ME, log

import nu
import nustd.kv as kv
import nustd.time
from nu.engine.validation import ValidationError
from nu.meta import ConstructionError, PyBrace
from nuspace.cell import Cell, add, detach, edit, set_attribute, set_content
from nuspace.errors import Missing, NuspaceError, Refused, Unbuildable
from nuspace.run import run
from nuspace.run.join import join
from nuspace.store import ROOT, Space


pytestmark = pytest.mark.timeout(30)

BOTH = pytest.mark.parametrize("cells", ["memory", "sqlite"], indirect=True)


# --- args ---


@pytest.mark.parametrize(
    ("args", "said"),
    [
        ("", "hi"),
        ("  \n\n", "hi"),
        ("# args = {'text': 'x'}\n  # nothing yet", "hi"),
        ("args = {}", "hi"),
        ("args = {'text': 'a'}", "a"),
        ("args = {'text': 'a', 'loud': True}", "a!"),
        ("args = {\r\n  'text': 'a'\r\n}\r\n", "a"),
        ("import math\n\ndef two():\n    return math.floor(2.5)\n\nargs = dict(text=two())", 2),
        ("args: dict = {}\nargs['text'] = '\u00e9'  # why", "\u00e9"),
        ("from __future__ import annotations\nargs = {'text': 'a'}", "a"),
        ("args = {'text': 'a'} \\", "a"),
        ("import nu\nargs = {'text': nu.Str('a').upper()}", "A"),
        ("import nu\nargs = {'text': nu.Str('a').upper(), 'loud': True}", "A!"),
    ],
)
async def test_args_are_what_the_source_sets(runs, args, said):
    assert await runs.run(runs.cell("a", "say", args)) == [said]


async def test_args_reach_the_body_as_they_are(runs):
    args = """
import nu
from nuspace.cell import Cell

class Report(nu.Shape):
    title = nu.StrRef.slot()

def go():
    return 1

args = {
    "n": 1, "none": None, "shape": Report, "call": go,
    "term": nu.Raise("evaluated"), "tools": (go, nu.Noop()), "cell": Cell.from_path("/x"),
}
"""
    types = "int", "NoneType", "ShapeMeta", "function", "Raise", "tuple", "Cell"
    said = await runs.run(runs.cell("a", "kinds", args))
    assert tuple(line.partition(": ")[2] for line in said) == types


async def test_a_term_in_args_is_evaluated_when_the_program_gets_to_it(runs):
    args = "from run_specs import log\nargs = {'text': 'first', 'then': log('then')}"
    assert await runs.run(runs.cell("a", "say", args)) == ["first", "then"]


async def test_names_in_the_args_stay_what_they_are(runs):
    """What is added after the args takes none of the names they use later on."""
    args = """
import nu

def join():
    return "mine"

def out():
    return join()

spec = "mine too"
args = {"text": nu.host(lambda: out() + ", " + spec)()}
"""
    assert await runs.run(runs.cell("a", "say", args)) == ["mine, mine too"]


@pytest.mark.parametrize(
    ("args", "reason", "line"),
    [
        ("args = {'text': 1", "'{' was never closed", 1),
        ("args = {\n'text': 1,\n'loud' 2}", "source does not parse: ", 3),
        ("\n\nargs = {'text': x}", "NameError: name 'x' is not defined", 3),
        ("import nope_not_there\nargs = {}", "No module named 'nope_not_there'", 1),
        ("def f():\n    return 1 / 0\n\nargs = {'text': f()}", "ZeroDivisionError", 2),
        ("import sys\nsys.exit(3)", "SystemExit: 3", 2),
        ("# no args yet\nif True:", "expected an indented block", None),
        ("{'text': 1}", "NameError: name 'args' is not defined", None),
        ("args = ['text']", "Refused: args is of type list, not a dict", None),
        ("args = None", "Refused: args is of type NoneType, not a dict", None),
        ("args = {1: 2}", "TypeError: ", None),
        ("args = {'txet': 1}", "say() got an unexpected keyword argument 'txet'", None),
        ("import nu\nargs = {'loud': nu.Bool(True)}", "a Nu term has no truth value", None),
    ],
)
async def test_bad_args_are_refused_with_their_line(runs, args, reason, line):
    cell = runs.cell("a", "say", args)
    with pytest.raises(Unbuildable) as raised:
        await runs.run(cell)
    message = str(raised.value)
    assert message.startswith(f"cell /a ({cell}) does not build from running.say: ")
    assert reason in message
    assert re.findall(r"\(args, line (\d+)\)", message) == ([str(line)] if line else [])
    assert "_nuspace" not in message
    assert isinstance(raised.value.__cause__, ConstructionError)
    assert runs.said == []


async def test_a_function_in_the_args_shows_the_cell_and_its_line_when_it_fails(runs):
    args = "import nu\ndef broken():\n    return 1 / 0\nargs = {'text': nu.host(broken)()}"
    one, other = runs.cell("a", "say", args), runs.cell("b", "say", "\n\n# another\nargs = {}")
    with pytest.raises(ZeroDivisionError) as raised:
        await runs.cells.run(nu.TryCatch(run(one), finally_=run(other)))
    frame = traceback.extract_tb(raised.value.__traceback__)[-1]
    assert (frame.filename, frame.lineno) == (f"<args of {one}>", 3)
    assert frame.line == "return 1 / 0"


# --- join ---


@pytest.mark.parametrize(
    ("spec", "args", "said"),
    [
        ("say", {}, ["hi"]),
        ("say", {"loud": True}, ["hi!"]),
        ("needs", {"name": "a"}, ["a", 1]),
        ("needs", {"size": 2, "name": "a"}, ["a", 2]),
        ("kinds", {}, []),
        ("kinds", {"spec": 1, "args": "", "self": ()}, ["spec: int", "args: str", "self: tuple"]),
    ],
)
async def test_join_gives_the_args_by_name(runs, spec, args, said):
    await runs.cells.run(join(f"running.{spec}", args))
    assert runs.said == said


@pytest.mark.parametrize(
    ("spec", "args", "error", "reason"),
    [
        ("running.nope", {}, Missing, "^the package running has no Spec nope$"),
        ("nope.say", {}, Missing, "^no package nope with Specs is installed$"),
        ("running.needs", {}, TypeError, "missing 1 required positional argument: 'name'"),
        ("running.needs", {"name": 1, "x": 2}, TypeError, "unexpected keyword argument 'x'"),
        ("running.needs", [], Refused, "^args is of type list, not a dict$"),
        ("running.raises", {}, KeyError, "in the body"),
    ],
)
def test_join_refuses_what_does_not_fit(spec, args, error, reason):
    with pytest.raises(error, match=reason):
        join(spec, args)


# --- failures ---


async def test_no_such_cell_is_missing(runs):
    for cell in (Cell.from_path("/nope"), Cell.from_id("nope"), "nope"):
        with pytest.raises(Missing, match=r"^no cell .*nope"):
            await runs.cells.run(run(cell))


async def test_a_cell_with_no_content_is_unbuildable(runs):
    with pytest.raises(Unbuildable, match=r"^cell / \(root\) has no content$"):
        await runs.run(ROOT)


@pytest.mark.parametrize(
    ("spec", "reason"),
    [
        ("nope", "Missing: the package running has no Spec nope"),
        ("nope.say", "Missing: no package nope with Specs is installed"),
        ("needs", "missing 1 required positional argument: 'name'"),
        ("raises", "KeyError: 'in the body'"),
        ("returns", "the Spec returned int, expected a Nu term"),
        ("lawless", "ValidationError: invalid program:"),
    ],
)
async def test_content_that_gives_no_program_names_the_cell_and_the_spec(runs, spec, reason):
    cell, spec = runs.cell("a", spec), content(spec)["spec"]
    with pytest.raises(Unbuildable) as raised:
        await runs.run(cell)
    assert str(raised.value).startswith(f"cell /a ({cell}) does not build from {spec}: ")
    assert reason in str(raised.value)
    assert "(args, line" not in str(raised.value)
    assert isinstance(raised.value.__cause__, (ConstructionError, ValidationError))


INNER = {
    "a plain error": (log(nu.Div(1, 0)), ZeroDivisionError),
    "one of ours": (detach("nope"), Missing),
    "source that does not build": (nu.mrun(nu.MSource("(").construct()), ConstructionError),
    "a program that breaks a law": (nu.mrun(nu.MNu.of(nu.Race(1, 2))), ValidationError),
}

#: Runs the cell ``child`` of the cell it is in.
RUN_CHILD = run(ME.at("child"))


@pytest.mark.parametrize("inner", INNER)
async def test_an_error_of_the_running_program_passes_as_it_is(runs, inner):
    term, error = INNER[inner]
    outer = runs.does("outer", RUN_CHILD)
    child = runs.does("child", term, parent=outer)
    for cell in (child, outer):
        with pytest.raises(error) as raised:
            await runs.run(cell)
        assert type(raised.value) is error


async def test_a_nested_cell_that_does_not_build_is_the_one_named(runs):
    outer = runs.does("outer", RUN_CHILD)
    child = runs.cell("child", "nope", parent=outer)
    with pytest.raises(Unbuildable, match=rf"^cell /outer/child \({child}\) does not build "):
        await runs.run(outer)


async def test_a_detached_cell_runs_and_has_its_id_for_a_name(runs):
    good, bad = runs.cell("a", "say"), runs.cell("b", "nope")
    await runs.cells.run(detach(good) >> detach(bad))
    assert await runs.run(good) == ["hi"]
    with pytest.raises(Unbuildable, match=f"^cell {bad} does not build from running.nope: "):
        await runs.run(bad)


@pytest.mark.parametrize(
    ("term", "reason"),
    [
        (nu.Iter([1, 2]), "the program is a stream, and nothing pulls it"),
        (nu.let(lambda n: nu.Iter(nu.List.of(n)), n=1), "the program is a stream"),
    ],
)
async def test_a_stream_is_unbuildable(runs, term, reason):
    cell = runs.does("a", term)
    with pytest.raises(Unbuildable, match=reason) as raised:
        await runs.run(cell)
    assert str(raised.value).startswith(f"cell /a ({cell}) does not build ")
    assert runs.said == []


async def test_a_failure_can_be_caught_and_the_program_goes_on(runs):
    failing = [run(ROOT), run("nope"), run(runs.cell("a", "raises")), run(runs.cell("b", "nope"))]
    caught = [nu.TryCatch(term, errors=NuspaceError, catch=log("no")) for term in failing]
    await runs.cells.run(nu.Sequential(*caught) >> run(runs.cell("c", "say")))
    assert runs.said == ["no"] * 4 + ["hi"]


# --- where it goes ---


def test_a_sync_run_runs_a_cell_that_does_not_wait_and_refuses_one_that_does(runs):
    runs.cells.run_sync(run(runs.cell("a", "say")))
    with pytest.raises(RuntimeError, match=r"async-only .* sync run"):
        runs.cells.run_sync(run(runs.does("b", log("no") >> nu.Timeout(30, log("no")))))
    assert runs.said == ["hi"]


@pytest.mark.parametrize("drive", ["sync", "on the loop", "on a thread"])
async def test_a_cell_that_blocks_runs_in_any_drive(runs, drive):
    cell = run(runs.does("a", nu.let(lambda _: log("slept"), _=nustd.time.sleep(0).is_null())))
    if drive == "sync":
        runs.cells.run_sync(cell)
    elif drive == "on the loop":
        await runs.cells.run(cell >> nu.Delay(0))
    else:
        await nu.arun(nu.ParallelThreaded(cell), runs.cells.ctx, max_parallel=2)
    assert runs.said == ["slept"]


PLACES = {
    "a sequence": lambda term: term >> term,
    "a branch": lambda term: nu.IfDo(nu.Bool(True), term),
    "a loop": lambda term: nu.ForEachDo([1, 2], lambda _: term),
    "a catch": lambda term: nu.TryCatch(nu.Raise("x"), catch=term),
    "a time limit": lambda term: nu.Timeout(30, term),
    "a race": lambda term: nu.Race(term, nu.Park()),
    "side by side": lambda term: nu.ParallelAsync(term, term),
}


@pytest.mark.parametrize("place", PLACES)
async def test_it_goes_where_a_flow_goes(runs, place):
    said = 2 if place in ("a sequence", "a loop", "side by side") else 1
    assert await runs.cells.run(PLACES[place](run(runs.cell("a", "say")))) is None
    assert runs.said == ["hi"] * said


@pytest.mark.parametrize(
    ("term", "yields"),
    [(nu.Int(5), 5), (nu.Noop(), None), (nu.Timeout(30, nu.Delay(0)), None), (Held.log.len(), 0)],
)
async def test_it_yields_what_the_program_yields(runs, term, yields):
    assert await runs.cells.run(run(runs.does("a", term))) == yields


async def test_it_goes_where_a_value_goes(runs):
    assert await runs.cells.run(nu.Int(run(runs.does("a", nu.Int(5)))) + 1) == 6


async def test_the_version_is_not_looked_at(runs):
    await runs.cells.run(add(ROOT, "a", spec="running.say", version="99"))
    assert await runs.run(Cell.from_path("/a")) == ["hi"]


@pytest.mark.parametrize("brace", [False, True], ids=["here", "in a venv"])
async def test_it_is_built_in_the_brace_around_it_and_evaluated_here(runs, brace):
    args = "from run_specs import log\nimport nu\n\ndef up(text):\n    return text.upper()\n"
    args += "args = {'text': nu.host(up)('a'), 'then': log('then')}"
    both = run(runs.cell("a", "built_in")) >> run(runs.cell("b", "say", args))
    broken = run(runs.cell("c", "say", "\nargs = {'text': x}"))
    if brace:
        path = os.pathsep.join([str(Path(run_specs.__file__).parent), *filter(None, sys.path)])
        venv = {"python": sys.executable, "env": {**os.environ, "PYTHONPATH": path}}
        both, broken = (nu.Bind(PyBrace, kwargs=venv, body=term) for term in (both, broken))
    await runs.cells.run(both)
    built_in, *said = runs.said
    assert (built_in != os.getpid()) == brace
    assert said == ["A", "then"]
    with pytest.raises(Unbuildable, match=r"NameError: name 'x' is not defined \(args, line 2\)$"):
        await runs.cells.run(broken)


# --- inside its caller ---


class Around(nu.Shape):
    """What a caller binds."""

    n = nu.IntRef.slot()


async def test_the_program_sees_what_is_bound_around_it(runs):
    cell = runs.does("a", log(Around.n + 1))
    await runs.cells.run(nu.let(Around, run(cell), n=1) >> nu.let(Around, run(cell), n=5))
    assert runs.said == [2, 6]
    with pytest.raises(LookupError, match="Around"):
        await runs.run(cell)


PARKED = nu.TryCatch(log("in") >> nu.Park(), finally_=log("out"))


@pytest.mark.parametrize("nested", [False, True], ids=["alone", "nested"])
async def test_it_is_cancelled_with_its_caller_and_closes_what_it_opened(runs, nested):
    cell = runs.does("a", RUN_CHILD if nested else PARKED)
    runs.does("child", PARKED, parent=cell)
    with runs.meanwhile(run(cell)) as task:
        await runs.until(lambda: runs.said == ["in"])
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert runs.said == ["in", "out"]


#: Waits until the root has the attribute ``go``.
GO = nu.WaitUntil(Cell(ROOT).on_change(), Cell(ROOT).attributes.contains("go"))


async def test_the_loser_of_a_race_is_ended(runs):
    with runs.meanwhile(nu.Race(run(runs.does("a", PARKED)), GO)) as task:
        await runs.until(lambda: runs.said == ["in"])
        await runs.cells.run(set_attribute(ROOT, "go", True))
        await task
    assert runs.said == ["in", "out"]


# --- transactions ---


@BOTH
async def test_no_bracket_is_open_while_the_program_runs(runs):
    """A bare read finds none, and others can write."""
    with pytest.raises(LookupError, match="no bracket is open"):
        await runs.run(runs.does("a", nu.print(Space.info.format)))
    with runs.meanwhile(run(runs.does("b", PARKED))) as task:
        await runs.until(lambda: runs.said == ["in"])
        await runs.cells.run(edit(ROOT, name="home"))
        assert not task.done()


@BOTH
async def test_a_program_has_transactions_of_its_own(runs):
    def both(then):
        return kv.atomic(add(ROOT, "x") >> set_attribute(ROOT, "n", 1) >> then)

    seen = nu.List.of(Cell.from_path("/x").exists(), Cell(ROOT).attributes)
    with pytest.raises(RuntimeError, match="stop"):
        await runs.run(runs.does("a", both(nu.Raise("stop"))))
    assert await runs.cells.run(seen) == [False, {}]
    await runs.run(runs.does("b", both(nu.Noop())))
    assert await runs.cells.run(seen) == [True, {"n": 1}]


@BOTH
async def test_spec_and_args_are_read_as_one(runs):
    """Never the Spec of one content with the args of another, which would not build."""
    cell = runs.cell("a", "say")
    say = set_content(cell, **content("say", "args = {'text': 'said'}"))
    needs = set_content(cell, **content("needs", "args = {'name': 'needed'}"))
    enough = threading.Event()

    def change():
        while not enough.is_set():
            runs.cells.run_sync(say >> needs)

    changing = asyncio.create_task(asyncio.to_thread(change))
    try:
        for _ in range(150):
            await runs.run(cell)
    finally:
        enough.set()
        await changing
    assert {"said", "needed"} <= set(runs.said)


# --- the cell changes, or runs many times ---


@BOTH
async def test_new_content_reaches_the_next_run_and_not_this_one(runs):
    cell = runs.does("a", log("old") >> GO >> log("still old"))
    with runs.meanwhile(run(cell)) as first:
        await runs.until(lambda: runs.said == ["old"])
        await runs.cells.run(set_content(cell, **content("say", "args = {'text': 'new'}")))
        assert await runs.run(cell) == ["new"]
        await runs.cells.run(set_attribute(ROOT, "go", True))
        await first
    assert runs.said == ["old", "new", "still old"]


async def test_a_cell_can_change_its_own_content_and_run_again(runs):
    cell = runs.does("a", log("first") >> set_content(ME, **content("say")) >> run(ME))
    assert await runs.run(cell) == ["first", "hi"]


@BOTH
async def test_one_cell_runs_many_times_at_once_and_each_on_its_own(runs):
    cell = runs.does("a", nu.let(lambda n: log("in") >> GO >> n.set(n + 1) >> log(n), n=0))
    with runs.meanwhile(nu.ParallelAsync(*[run(cell)] * 20)) as task:
        await runs.until(lambda: runs.said == ["in"] * 20)
        await runs.cells.run(set_attribute(ROOT, "go", True))
        await task
    assert runs.said == ["in"] * 20 + [1] * 20


@pytest.mark.parametrize("limit", [1, 2])
async def test_running_cells_take_no_place_of_max_parallel(runs, limit):
    """More of them than places, inside each other and side by side, and each one stays."""
    nested = runs.does("bottom", PARKED)
    for depth in range(5):
        nested = runs.does(f"d{depth}", run(nested))
    beside = nu.ForEachParAsync([runs.does(f"b{n}", PARKED) for n in range(5)], run)
    both = nu.ForEachParAsync([1, 2], lambda n: nu.IfDo(n == 1, run(nested), beside))
    task = asyncio.create_task(nu.arun(both, runs.cells.ctx, max_parallel=limit))
    try:
        await runs.until(lambda: runs.said == ["in"] * 6)
    finally:
        task.cancel()
        await asyncio.wait([task])
    assert runs.said == ["in"] * 6 + ["out"] * 6


async def test_a_cell_that_only_runs_itself_fails_as_a_function_does(runs):
    with pytest.raises((RecursionError, Unbuildable), match="maximum recursion depth"):
        await runs.run(runs.does("a", run(ME)))
    assert await runs.run(runs.cell("b", "say")) == ["hi"]
