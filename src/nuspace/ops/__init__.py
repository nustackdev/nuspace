"""What can be done to a space. Every op is a term with its own commit."""

from .changes import add, attach, del_attribute, detach, edit, make, set_attribute


__all__ = ["add", "attach", "del_attribute", "detach", "edit", "make", "set_attribute"]
