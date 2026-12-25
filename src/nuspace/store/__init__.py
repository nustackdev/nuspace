"""The store of a space.

- :mod:`.space`: the root shape, ``Space``.
- :mod:`.cell`: the shapes of a cell.
- :mod:`.new`: what a new cell starts with.
- :mod:`.init`: the term that makes a store ready.
"""

from .cell import Content, Node
from .init import init_space
from .new import new_id, new_node
from .space import FORMAT, ROOT, Info, Space


__all__ = ["FORMAT", "ROOT", "Content", "Info", "Node", "Space", "init_space", "new_id", "new_node"]
