"""A space on this machine: files in a directory, and a process for each Page.

- :func:`run`: the space itself, made if missing, kept going.
- :func:`open`: a program inside a space that is running, from any process.

Both are terms. Building one touches nothing, all is done and checked as it runs.

- :mod:`.layout`: where everything lies.
- :mod:`.meta`: the file that says what made the space, and who is refused.
- :mod:`.binding`: the stores, and the Redis between them.
- :mod:`.opening`: all of it around the cells, in order.
"""

from .meta import SpaceRefused
from .opening import open, run


__all__ = ["SpaceRefused", "open", "run"]
