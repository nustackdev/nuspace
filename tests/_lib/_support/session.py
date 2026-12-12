"""A tab's session with no socket, for tests and benches that boot a tab's feeds in process.

Besides keeping the frames, it joins them the way the browser does: the
space store (``set_nodes``, ``drop_nodes``, ``set_planes``, ``set_status``
on ``space``), each slot's node (``shell/slots/<slot>``) and the planes tree.
"""

from __future__ import annotations

from nustd.ui.core import OP_NOTIFY, Frame, WsSession


__all__ = ["SPACE", "FakeSession"]


#: Where the SpaceRef node sits.
SPACE = ("space",)

#: Where the ShellRef node sits.
SHELL = ("shell",)


class FakeSession(WsSession):
    """A session with no socket: frames sent are kept, notifies are fired by hand."""

    def __init__(self) -> None:
        super().__init__(ws=None)
        self.frames: list[Frame] = []

    async def send(self, frame: Frame) -> None:
        self.frames.append(frame)

    def notify(self, path: tuple[str, ...], payload: dict) -> None:
        self._dispatch(Frame(OP_NOTIFY, ref=path, payload=payload))

    # --- Sending ----------------------------------------------------------------

    def space_event(self, event: str, **fields: object) -> None:
        """One SpaceRef event, as the browser emits it."""
        self.notify(SPACE, {"event": event, **fields})

    def shell_event(self, event: str, **fields: object) -> None:
        """One ShellRef event, as the browser emits it."""
        self.notify(SHELL, {"event": event, **fields})

    def open_slots(self, *planes: str, params: dict | None = None, **slots: str) -> None:
        """``slots.open``: slot ``x<plane>`` per plane given, then any ``slot=plane`` pairs, left to right."""
        shown = {f"x{p}": p for p in planes} | slots
        given = params or {}
        listed = [
            {"slot": s, "plane": p, "params": given.get(s, {}), "viewer": ""}
            for s, p in shown.items()
        ]
        self.shell_event("slots.open", slots=listed)

    # --- What went out ------------------------------------------------------------

    def writes(self, op: str, at: tuple[str, ...] | None = None) -> list[dict]:
        return [
            f.payload
            for f in self.frames
            if isinstance(f.payload, dict)
            and f.payload.get("op") == op
            and (at is None or tuple(f.ref) == at)
        ]

    def slot(self, slot: str, op: str) -> list[dict]:
        """The writes of ``op`` on slot ``slot``'s node."""
        return self.writes(op, ("shell", "slots", slot))

    def answers(self) -> dict[str, object]:
        """Every SpaceRef answer by its token."""
        return {
            f.payload["token"]: f.payload["value"]
            for f in self.frames
            if f.op == "answer" and tuple(f.ref) == SPACE
        }

    # --- What the browser holds, from the writes so far -----------------------------

    def nodes(self) -> dict[str, dict]:
        """The space store's nodes by id: upserts merged, drops applied."""
        out: dict[str, dict] = {}
        for w in self.writes_on(SPACE):
            if w["op"] == "set_nodes":
                for row in w["nodes"]:
                    out[row["id"]] = {**out.get(row["id"], {}), **row}
            elif w["op"] == "drop_nodes":
                for i in w["ids"]:
                    out.pop(i, None)
        return out

    def dropped(self) -> set[str]:
        """Every id a ``drop_nodes`` named and no later ``set_nodes`` brought back."""
        gone: set[str] = set()
        for w in self.writes_on(SPACE):
            if w["op"] == "drop_nodes":
                gone |= set(w["ids"])
            elif w["op"] == "set_nodes":
                gone -= {r["id"] for r in w["nodes"]}
        return gone

    def planes(self) -> dict[str, list[str]]:
        """Every parent's child planes, as the last ``set_planes`` for it said."""
        return {w["parent"]: list(w["ids"]) for w in self.writes("set_planes", SPACE)}

    def statuses(self, slot: str) -> dict[str, dict]:
        """One slot's statuses by id, the latest per id."""
        return {w["id"]: w for w in self.writes("set_status", SPACE) if w["slot"] == slot}

    def held(self, slot: str) -> dict:
        """What slot ``slot``'s node holds: ``plane``, ``trail``, ``fallback``, ``explorer``."""
        out: dict = {"fallback": None}
        for w in self.writes_on(("shell", "slots", slot)):
            if w["op"] == "set_slot":
                out["plane"], out["trail"] = w["plane"], w["trail"]
            elif w["op"] == "set_fallback":
                out["fallback"] = (
                    None if "fallback" in w else {"reason": w["reason"], "error": w["error"]}
                )
            elif w["op"] == "set_explorer":
                out["explorer"] = w["info"]
        return out

    def tree(self) -> dict[str, dict]:
        """The planes tree as the browser joins it: every listed plane with its branch's ``children``.

        The space row (``space``) is there once its branch shipped.
        """
        nodes, planes = self.nodes(), self.planes()
        out: dict[str, dict] = {}
        if "space" in planes:
            out["space"] = {"id": "space", "kind": "space", "children": planes["space"]}
        for ids in planes.values():
            for i in ids:
                if i in nodes:
                    out[i] = {**nodes[i], "children": planes.get(i, [])}
        return out

    def writes_on(self, at: tuple[str, ...]) -> list[dict]:
        """Every tagged write on ``at``, in order."""
        return [
            f.payload
            for f in self.frames
            if tuple(f.ref) == at and isinstance(f.payload, dict) and "op" in f.payload
        ]
