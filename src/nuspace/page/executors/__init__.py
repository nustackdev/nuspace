"""How the Blocks of a Page run, one for each kind of Page.

- :func:`supervise` (:mod:`.supervise`): all of them, side by side.
- :func:`web.lazy_list <.web.lazy_list>` (:mod:`.web`): those that are loaded.
- :class:`Executor` (:mod:`.base`): what each is, for one of your own.
"""

from . import web
from .base import Executor
from .supervise import Supervise, supervise


__all__ = ["Executor", "Supervise", "supervise", "web"]
