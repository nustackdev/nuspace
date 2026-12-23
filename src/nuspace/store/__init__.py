"""The store of a space: its shapes, and the term that makes it ready."""

from .init import init_space, new_node
from .space import FORMAT, ROOT, Content, Info, Node, Space


__all__ = ["FORMAT", "ROOT", "Content", "Info", "Node", "Space", "init_space", "new_node"]
