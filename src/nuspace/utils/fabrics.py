"""The fabrics a built term uses, read off the term itself.

- :data:`GetFabricsList`: the fabric names a built term uses, eg ``["ui"]``.
- :func:`written`: what a prog write works out: one build, its fabrics,
  and the prog judged by the core laws.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nu.meta
import nu.tree
from nu.engine.validation import ValidationError
from nustd.ui.core import Ref as UiRef


if TYPE_CHECKING:
    from collections.abc import Mapping


__all__ = ["UI", "GetFabricsList", "written"]


#: The ui fabric's name in ``Cell.fabrics``.
UI = "ui"


def _fabrics_list(term: nu.Nu) -> list[str]:
    """The fabrics ``term`` uses: ``["ui"]`` when it holds a nustd ui ``Ref``, else ``[]``.

    TODO: list every fabric the term uses, not only ui.
    """
    drawn = nu.tree.find_first(term, lambda node: isinstance(node, UiRef)) is not None
    return [UI] if drawn else []


GetFabricsList = nu.host(_fabrics_list, name="GetFabricsList")


def written(
    prog: nu.StrArg, *, scope: Mapping[str, object], skip_validation: nu.BoolArg = False
) -> nu.Nu:
    """The fabrics ``prog`` uses, built once in ``scope``, then compiled and validated.

    What every prog write works out (``node.add``, ``set_prog``): the one
    build serves both the fabrics and the check. Validation is the core
    laws, the ones ``nu.run`` holds a program to; runs never check, the
    write does. It never fails a write: a prog that does not build or
    does not validate yields ``[]`` (no fabric) and is stored as it is.
    Nothing else is kept of the failure.

    Args:
        prog: The source.
        scope: What its entry point is offered (``plane``, ``cell``).
        skip_validation: True (or a term yielding it): built for its fabrics
            only, no compile, no check (spec installs, builtin progs).

    Yields:
        The fabric names, eg ``["ui"]``, or ``[]``.
    """

    def judged(term: nu.ObjectRef) -> nu.Nu:
        # Bound, not sequenced: the check is a query, its yield unread.
        checked = nu.MNu(term).compile().validate()
        validated = nu.let(lambda _program: GetFabricsList(term), _program=checked)
        return nu.If(skip_validation, GetFabricsList(term), validated)

    found = nu.let(judged, term=nu.MSource(prog).construct(scope=scope))
    return nu.TryCatch(
        found, errors=(nu.meta.ConstructionError, ValidationError), catch=nu.Literal([])
    )
