"""The store of a space: its shapes, the term that makes it ready, and what a new cell starts with."""

from .init import init_space
from .node import new_id, new_node
from .space import FORMAT, ROOT, Content, Info, Node, Space


__all__ = ["FORMAT", "ROOT", "Content", "Info", "Node", "Space", "init_space", "new_id", "new_node"]
