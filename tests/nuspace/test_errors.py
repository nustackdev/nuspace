"""The errors: a type for each reason, one base to catch them all."""

from __future__ import annotations

import pickle

import pytest

import nu
from nuspace.errors import Exists, Missing, NuspaceError, Refused, Unbuildable


ERRORS = (Missing, Exists, Refused, Unbuildable)


@pytest.mark.parametrize("error", ERRORS)
def test_no_reason_is_a_case_of_another(error):
    assert error.__bases__ == (NuspaceError,)


@pytest.mark.parametrize("error", ERRORS)
def test_a_term_raises_it_at_run_time_and_one_except_catches_it(error):
    term = nu.IfDo(nu.Bool(True), nu.Raise("no such cell", exc_cls=error))
    with pytest.raises(error, match="no such cell"):
        nu.run(term)
    with pytest.raises(NuspaceError):
        nu.run(term)


@pytest.mark.parametrize("error", ERRORS)
def test_an_error_reaches_another_process_whole(error):
    copy = pickle.loads(pickle.dumps(error("no cell x")))  # noqa: S301
    assert (type(copy), str(copy)) == (error, "no cell x")
