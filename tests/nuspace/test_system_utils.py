"""The error policies every fold arm runs under, and the web arms built on them."""

from __future__ import annotations

import select
import subprocess
import sys

import nu
import nuspace
import nustd.kv
from nu.lang import UNSET
from nuspace.shapes import ROOT, State
from nuspace.shapes.stores import STATE_STORE
from nuspace.utils.policies import isolated, kept, report, restarting
from nuspace.web.drivers._arms import Arms, field_str


#: A command that raises when it runs: a flow body must be one.
BOOM = nu.print(nu.Div(1, 0))


def _lines(capsys) -> list[str]:
    return capsys.readouterr().out.splitlines()


async def _run(term: nu.Nu) -> object:
    value, _ = await nu.arun(term)
    return value


# --- report and the policies ---------------------------------------------------


def test_a_report_reaches_a_piped_stdout_when_it_is_said():
    """A worker's stdout is a pipe under anything but a terminal, block buffered: a report is not held in it."""
    said = "import time, nu; from nuspace.utils.policies import report; "
    said += "nu.run(report('t', 'x', 'boom')); time.sleep(60)"
    # Our own interpreter, a fixed script.
    proc = subprocess.Popen([sys.executable, "-c", said], stdout=subprocess.PIPE)  # noqa: S603
    try:
        ready, _, _ = select.select([proc.stdout], [], [], 30)
        assert ready, "the report was held in the buffer"
        assert proc.stdout.readline() == b"nuspace t x: boom\n"
    finally:
        proc.kill()
        proc.wait()


async def test_report_says_name_id_and_error_on_one_line(capsys):
    await _run(report("reload", "p1", nu.Str("boom")) >> report("init", UNSET, nu.Str("gone")))
    assert _lines(capsys) == ["nuspace reload p1: boom", "nuspace init: gone"]


async def test_isolated_reports_the_raise_and_ends_the_arm(capsys):
    await _run(isolated(BOOM, "web viewer", "planes.open") >> nu.print("after"))
    assert _lines(capsys) == ["nuspace web viewer planes.open: division by zero", "after"]


async def test_isolated_passes_a_clean_arm_through(capsys):
    await _run(isolated(nu.print("ran"), "x"))
    assert _lines(capsys) == ["ran"]


async def test_restarting_runs_a_failing_arm_again_and_reports_every_failure(capsys):
    """Fails, waits the delay, fails again: a report per failure, the same wait each time."""
    await _run(nu.Race(restarting(BOOM, "supervisor", "p1", delay=0.1), nu.Delay(1.5)))
    lines = _lines(capsys)
    # No backoff: about fifteen attempts fit, where a doubling wait (0.1, 0.2, 0.4, 0.8) fits four.
    assert len(lines) >= 6, lines
    assert set(lines) == {"nuspace supervisor p1: division by zero"}


async def test_restarting_waits_its_delay_between_attempts(capsys):
    """A long delay: one failure, then the wait, nothing else before the race ends it."""
    await _run(nu.Race(restarting(BOOM, "reload", delay=5.0), nu.Delay(0.5)))
    assert _lines(capsys) == ["nuspace reload: division by zero"]


async def test_restarting_ends_with_a_clean_arm(capsys):
    await _run(restarting(nu.print("ran"), "nav"))
    assert _lines(capsys) == ["ran"]


async def test_kept_runs_a_failing_arm_again_waiting_longer_each_time(capsys):
    """0.1 s, then 0.2, then 0.4: four attempts fit in a second, where a fixed wait fits ten."""
    await _run(nu.Race(kept(BOOM, "web t", "x", delay=0.1), nu.Delay(1.0)))
    lines = _lines(capsys)
    assert 3 <= len(lines) <= 5, lines
    assert set(lines) == {"nuspace web t x: division by zero"}


async def test_kept_ends_with_a_clean_arm(capsys):
    await _run(kept(nu.print("ran"), "web t"))
    assert _lines(capsys) == ["ran"]


# --- web arms ----------------------------------------------------------------------


class _Tick(nu.Shape):
    a = nustd.kv.IntRef.slot()
    b = nustd.kv.IntRef.slot()


#: Root's state, reached by id: these arms read State only, no Space to resolve a path in.
TICK = State.nodes[ROOT].to(nustd.kv.ShapeRef.slot(_Tick))


def _stores(body: nu.Nu) -> nu.Nu:
    return nu.With(
        nustd.kv.memory_navigator(tags=(State,)),
        body=nuspace.atomic(STATE_STORE.init()) >> body,
    )


def _bump(ref: nu.Nu) -> nu.Nu:
    return nuspace.atomic(ref.set(ref.fallback(0) + 1))


def _ship() -> nu.Nu:
    return nu.print(nuspace.atomic(TICK.a.fallback(0)), nuspace.atomic(TICK.b.fallback(0)))


def _states(ship: nu.Nu) -> nu.Nu:
    changes = [nuspace.atomic(TICK.a.on_change()), nuspace.atomic(TICK.b.on_change())]
    return Arms("t").states("tick", changes, ship)


async def test_states_ships_on_a_change_of_any_filter(capsys):
    steps = nu.Delay(0.2) >> _bump(TICK.a) >> nu.Delay(0.2) >> _bump(TICK.b) >> nu.Delay(0.2)
    await _run(_stores(nu.Race(_states(_ship()), steps)))
    lines = _lines(capsys)
    assert lines[0] == "0 0"
    assert "1 0" in lines
    assert lines[-1] == "1 1"


async def test_states_guard_reports_a_raising_ship_and_keeps_the_feed(capsys):
    """A ship that raises is reported per wake; the arm stays subscribed."""
    steps = nu.Delay(0.2) >> _bump(TICK.a) >> nu.Delay(0.2)
    await _run(_stores(nu.Race(_states(BOOM), steps)))
    lines = _lines(capsys)
    assert len(lines) >= 2
    assert set(lines) == {"nuspace web t tick: division by zero"}


async def test_guard_ends_a_dead_arm_without_taking_its_siblings(capsys):
    arms = Arms("t")
    dead = arms.guard(BOOM, "dead")
    alive = nu.Delay(0.1) >> nu.print("alive")
    await _run(nu.ParallelAsync(dead, alive))
    assert _lines(capsys) == ["nuspace web t dead: division by zero", "alive"]


async def test_an_arm_whose_watch_fails_once_is_watched_again_and_ships(capsys):
    """The first try raises before it ships (a subscription not confirmed): the arm is run again, not lost."""
    first = nu.Int(nuspace.atomic(TICK.b.fallback(0))) == 0
    failing_once = nu.IfDo(first, _bump(TICK.b) >> BOOM)
    arm = Arms("t").kept(
        failing_once >> nu.Reconcile(nuspace.atomic(TICK.a.on_change()), _ship()), "tick"
    )
    steps = nu.Delay(1.0) >> _bump(TICK.a) >> nu.Delay(0.2)
    await _run(_stores(nu.Race(arm, steps)))
    lines = _lines(capsys)
    assert lines[0] == "nuspace web t tick: division by zero"
    assert lines[1:3] == ["0 1", "1 1"], lines


async def test_toasted_reports_and_passes_type_and_message_on(capsys):
    """With no toast ref the failure is reported only; the field read names what was malformed."""
    arms = Arms("t")
    term = arms.toasted(nu.print(field_str(nu.Literal({"x": 1}), "title")), "rename")
    await _run(term >> nu.print("after"))
    (said, after) = _lines(capsys)
    assert said.startswith("nuspace web t rename: malformed event: 'title' must be a string")
    assert after == "after"
