"""Membership: which Blocks a Page holds, and who may change that from the browser.

- :class:`Add` (:mod:`.add`): new Blocks.
- :class:`Remove` (:mod:`.remove`): Blocks go, and come back.
- :class:`MembershipRef` (:mod:`.ref`): what the browser asks, and the answer.

Whatever a line has of them, a Page shows and runs what anybody else adds.
"""

from .add import Add
from .ref import MembershipRef
from .remove import Remove


__all__ = ["Add", "MembershipRef", "Remove"]
