"""What is written down of a run. Every op is a term with its own commit.

- :mod:`.add`: a run began.
- :mod:`.end`: a run ended, and how.

:func:`nuspace.run.run` does both by itself. They are here for whoever runs a
cell in another way. Neither starts or stops anything.
"""

from .add import add
from .end import end


__all__ = ["add", "end"]
