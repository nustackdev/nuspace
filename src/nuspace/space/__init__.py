"""A space: a directory with its stores and maybe Specs of its own, opened and kept going.

- :mod:`.disk`: where things lie in it, and what an older one looks like.
- :mod:`.open`: all that is around its cells, and what they start with.
"""

from .disk import OldSpace, data_dir, is_space, nearest_space
from .open import open_space, stores


__all__ = ["OldSpace", "data_dir", "is_space", "nearest_space", "open_space", "stores"]
