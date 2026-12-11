"""A tab's session with no socket, for tests and benches that boot a tab's feeds in process."""

from __future__ import annotations

from nustd.ui.core import OP_NOTIFY, Frame, WsSession


__all__ = ["PANE_OPS", "FakeSession"]


#: What one pane ships, each from its own watch.
PANE_OPS = ("set_head", "set_trail", "set_cells", "set_status", "set_plane_info")


class FakeSession(WsSession):
    """A session with no socket: frames sent are kept, notifies are fired by hand."""

    def __init__(self) -> None:
        super().__init__(ws=None)
        self.frames: list[Frame] = []

    async def send(self, frame: Frame) -> None:
        self.frames.append(frame)

    def notify(self, path: tuple[str, ...], payload: dict) -> None:
        self._dispatch(Frame(OP_NOTIFY, ref=path, payload=payload))

    def writes(self, op: str, at: tuple[str, ...] | None = None) -> list[dict]:
        return [
            f.payload
            for f in self.frames
            if isinstance(f.payload, dict)
            and f.payload.get("op") == op
            and (at is None or tuple(f.ref) == at)
        ]

    def pane(self, pane: str, op: str) -> list[dict]:
        return self.writes(op, ("viewer", "panes", pane))

    def counts(self, pane: str) -> dict[str, int]:
        """How many times each of the pane's feeds shipped, and the desk titles."""
        got = {op: len(self.pane(pane, op)) for op in PANE_OPS}
        got["set_titles"] = len(self.writes("set_titles"))
        return got
