"""How the Blocks of a Page run, one for each kind of Page.

An executor is a function that returns a term, which runs beside all else a
Page does and never ends by itself.

- :func:`supervise` (:mod:`.supervise`): all of them, side by side.
"""

from .supervise import supervise


__all__ = ["supervise"]
