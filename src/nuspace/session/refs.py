"""``SessionPipeRef``: the end of the pipe beside the server, for a program to ask."""

from __future__ import annotations

import nu

from .fabric import SessionPipe


__all__ = ["SessionPipeRef"]


class SessionPipeRef(nu.FabricRef):
    """The bound :class:`SessionPipe`. NULL when there is none."""

    fabric = SessionPipe

    def address(self) -> nu.Str:
        """Where it listens, ``host:port``: what a :class:`ConnectedSession` is given."""
        return nu.Str(nu.GetAttr(self, "address"))
