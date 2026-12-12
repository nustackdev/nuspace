"""A tab's session with no socket, for tests and benches that boot a tab's feeds in process."""

from __future__ import annotations

from nustd.ui.core import OP_NOTIFY, Frame, WsSession


__all__ = ["PANE_OPS", "FakeSession"]


#: What one pane ships, each from its own watch.
PANE_OPS = (
    "set_head",
    "set_trail",
    "set_order",
    "set_cell",
    "set_cell_status",
    "set_plane_info",
)

#: What the tab ships outside its panes, counted beside them.
TAB_OPS = ("set_branch", "set_titles")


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
        """How many times each of the pane's feeds shipped, and the tab's sidebar and desk titles."""
        got = {op: len(self.pane(pane, op)) for op in PANE_OPS}
        for op in TAB_OPS:
            got[op] = len(self.writes(op))
        return got

    # --- What the browser holds, from the writes so far --------------------------

    def _pane_writes(self, pane: str) -> list[dict]:
        at = ("viewer", "panes", pane)
        return [
            f.payload
            for f in self.frames
            if tuple(f.ref) == at and isinstance(f.payload, dict) and "op" in f.payload
        ]

    def cells(self, pane: str) -> list[dict]:
        """The pane's cells as the browser draws them: the order's, with their contents landed.

        Each ``{id, name, source, draws, classes}``, in order.
        """
        order: list[dict] = []
        bodies: dict[str, dict] = {}
        for w in self._pane_writes(pane):
            if w["op"] == "set_order":
                order = w["cells"]
                listed = {c["id"] for c in order}
                bodies = {k: v for k, v in bodies.items() if k in listed}
            elif w["op"] == "set_cell":
                bodies[w["cell"]["id"]] = w["cell"]
        return [{**bodies[c["id"]], "name": c["name"]} for c in order if c["id"] in bodies]

    def layout(self, pane: str) -> dict[str, list[dict]] | None:
        """The layout the pane's last ``set_order`` shipped, every area, ``None`` before one."""
        got = self.pane(pane, "set_order")
        return got[-1]["layout"] if got else None

    def statuses(self, pane: str) -> dict[str, dict]:
        """The pane's statuses by cell, as the browser keeps them: the latest per cell."""
        out: dict[str, dict] = {}
        for w in self.pane(pane, "set_cell_status"):
            out[w["status"]["cell_id"]] = w["status"]
        return out

    def tree(self) -> dict[str, dict]:
        """The sidebar's rows by id, each with its branch's ``children``, as the browser joins ``set_branch`` writes.

        The space row (``space``) is there once its branch shipped.
        """
        rows: dict[str, dict] = {}
        branches: dict[str, list[str]] = {}
        for w in self.writes("set_branch", ("sidebar",)):
            parent, ids = w["parent"], list(w["ids"])
            for row in w["rows"]:
                rows[row["id"]] = row
            for i in branches.get(parent, []):
                if i not in ids and rows.get(i, {}).get("parent") == parent:
                    del rows[i]
            branches[parent] = ids
        out = {k: {**r, "children": branches.get(k, [])} for k, r in rows.items()}
        if "space" in branches:
            out = {"space": {"id": "space", "kind": "space", "children": branches["space"]}, **out}
        return out
