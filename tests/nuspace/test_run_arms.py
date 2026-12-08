"""``local.run``'s arms when a driver is lost: started again, until it crash loops.

Each arm runs on a pool of real workers, its driver stood in for by a term
that ends or dies on cue (:mod:`_support.webs`), its waits shortened.
"""

from __future__ import annotations

import functools

import pytest
from _support import webs

import nu
import nustd.fs
import nustd.pool
from nuspace.space.local import watch
from nuspace.space.local.layout import DATA
from nustd.pool.pools import mp


class Out(nu.Shape):
    code = nu.IntRef.slot()


def _web_arm_ends(
    capfd, monkeypatch, tmp_path, *, serves: float, healthy: float, within: float
) -> tuple[int, int | None, str]:
    """How many times run's web arm restarted a web that ends after ``serves`` seconds, in ``within`` seconds, and the status it wrote."""
    monkeypatch.setattr(watch, "DELAY", 0.01)
    monkeypatch.setattr(watch, "MAX_DELAY", 0.02)
    arm = watch.web_arm(
        functools.partial(webs.ends_after, serves),
        "/nowhere",
        watch.UNSET,
        Out.code,
        healthy=healthy,
    )
    body = nu.Race(arm, nu.Delay(within))
    pooled = mp.pool(name="nuspace-test-run", grace=5, tags=(watch.POOL_TAG,), body=body)
    pooled = nustd.fs.mount(str(tmp_path), tag=DATA, body=pooled)
    out: dict = {}
    nu.eval_in_loop(nu.compile(pooled), nu.Context().bind(dict, out, Out))
    said = capfd.readouterr().err
    return said.count("starting it again"), out.get("code"), said


def test_a_web_crash_looping_stops_run_after_its_restarts(capfd, monkeypatch, tmp_path):
    restarts, code, said = _web_arm_ends(
        capfd, monkeypatch, tmp_path, serves=0.0, healthy=60.0, within=60.0
    )
    assert restarts == watch.RESTARTS, said
    assert code == 1
    assert f"{watch.RESTARTS + 1} times, stopping" in said


def test_a_web_that_served_a_while_gets_its_restarts_back(capfd, monkeypatch, tmp_path):
    """Ends more often than RESTARTS, each after serving past ``healthy``: never given up.

    Each web serves 2 s against a healthy mark of 1.5 s, so worker start up
    time cannot be what tips it over.
    """
    restarts, code, said = _web_arm_ends(
        capfd, monkeypatch, tmp_path, serves=2.0, healthy=1.5, within=25.0
    )
    assert restarts > watch.RESTARTS + 1, said
    assert code is None
    assert "stopping" not in said


def _kernel_arm_ends(
    capfd, monkeypatch, tmp_path, kernel, *, within: float = 60.0
) -> tuple[int, int | None, str]:
    """Run's kernel arm on ``kernel``: how many restarts it said, the status it wrote, what it said."""
    monkeypatch.setattr(watch, "DELAY", 0.01)
    monkeypatch.setattr(watch, "MAX_DELAY", 0.02)
    arm = watch.kernel_arm(kernel, "/nowhere", Out.code)
    body = nu.Race(arm, nu.Delay(within))
    pooled = mp.pool(name="nuspace-test-run", grace=5, tags=(watch.POOL_TAG,), body=body)
    pooled = nustd.fs.mount(str(tmp_path), tag=DATA, body=pooled)
    out: dict = {}
    nu.eval_in_loop(nu.compile(pooled), nu.Context().bind(dict, out, Out))
    said = capfd.readouterr().err
    return said.count("starting it again"), out.get("code"), said


def test_a_kernel_lost_is_started_again_and_a_crash_loop_stops_run(capfd, monkeypatch, tmp_path):
    kernel = functools.partial(webs.exits, 3)
    restarts, code, said = _kernel_arm_ends(capfd, monkeypatch, tmp_path, kernel)
    assert restarts == watch.RESTARTS, said
    assert "the kernel exited (3, crashed), starting it again" in said
    assert f"{watch.RESTARTS + 1} times, stopping web" in said
    assert code == 3


@pytest.mark.parametrize(
    ("kernel", "status", "words"),
    [
        (webs.returns, 0, "the kernel ended, stopping web"),
        (webs.refused, watch.REFUSED, "the kernel was refused"),
        (webs.raises, 1, "the kernel failed (ValueError: store is corrupt), stopping web"),
    ],
    ids=["ended", "refused", "raises"],
)
def test_a_kernel_that_ends_is_refused_or_raises_stops_run_at_once(
    capfd, monkeypatch, tmp_path, kernel, status, words
):
    restarts, code, said = _kernel_arm_ends(capfd, monkeypatch, tmp_path, kernel)
    assert restarts == 0, said
    assert words in said
    assert code == status
