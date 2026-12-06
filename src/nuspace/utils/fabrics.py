"""The fabrics a built term uses, read off the term itself.

- :data:`GetFabricsList`: the fabric names a built term uses, eg ``["ui"]``.
"""

from __future__ import annotations

import nu
import nu.tree
from nustd.ui.core import Ref as UiRef


__all__ = ["UI", "GetFabricsList"]


#: The ui fabric's name in ``Cell.fabrics``.
UI = "ui"


def _fabrics_list(term: nu.Nu) -> list[str]:
    """The fabrics ``term`` uses: ``["ui"]`` when it holds a nustd ui ``Ref``, else ``[]``.

    TODO: list every fabric the term uses, not only ui.
    """
    drawn = nu.tree.find_first(term, lambda node: isinstance(node, UiRef)) is not None
    return [UI] if drawn else []


GetFabricsList = nu.host(_fabrics_list, name="GetFabricsList")
