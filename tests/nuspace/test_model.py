"""Long random runs of changes, on a real space and on the plain one of ``space_model``.

After every step the whole store is compared, and so is each refusal. A failure
prints its seed and the shortest run that still fails. For a longer run::

    NUSPACE_MODEL_RUNS=50 pytest tests/nuspace/test_model.py
"""

from __future__ import annotations

import os
from random import Random

import pytest
from space_model import STORES, Change, outcomes, play, random_steps, shortest

from nuspace.errors import Exists, Missing, Refused


#: How many seeds each store gets, in sync and in async.
RUNS = int(os.environ.get("NUSPACE_MODEL_RUNS", "1"))
STEPS = 150
WAYS = [(store, how) for store in STORES for how in ("sync", "async")]


def steps_of(seed):
    return random_steps(Random(seed), STEPS)  # noqa: S311


@pytest.mark.parametrize(("store", "how"), WAYS)
@pytest.mark.parametrize("run", range(RUNS))
async def test_a_space_does_what_the_spec_says(open_store, store, how, run):
    seed = f"{store}-{how}-{run}"

    async def played(steps):
        with open_store(store, sync=how == "sync") as space:
            await play(steps, space)

    async def fails(steps):
        try:
            await played(steps)
        except Exception:
            return True
        return False

    steps = steps_of(seed)
    try:
        await played(steps)
    except Exception as error:
        needed = "\n".join(map(repr, await shortest(steps, fails)))
        pytest.fail(f"seed {seed}: {error}\nthis is enough to fail:\n{needed}")


def test_the_runs_reach_every_change_and_every_refusal():
    seeds = [f"{store}-{how}-0" for store, how in WAYS]
    seen = set().union(*(outcomes(steps_of(seed)) for seed in seeds))
    reasons = {
        "make": (),
        "add": (Missing, Exists, Refused),
        "attach": (Missing, Exists, Refused),
        "detach": (Missing, Refused),
        "edit": (Missing, Exists, Refused),
        "set_attribute": (Missing, Refused),
        "del_attribute": (Missing, Refused),
        "set_content": (Missing, Refused),
    }
    expected = {(op, reason) for op, refused in reasons.items() for reason in (None, *refused)}
    assert seen - {("init_space", None)} == expected


async def test_a_failing_run_is_cut_down_to_what_it_needs():
    steps = steps_of("any")
    first, last = Change("make", {"new": "x"}), Change("detach", {"cell": "x"})
    steps.insert(20, [first])
    steps.insert(50, [steps[0][0], last])

    async def fails(steps):
        flat = [change for step in steps for change in step]
        return first in flat and last in flat[flat.index(first) :]

    assert await shortest(steps, fails) == [[first], [last]]
