"""A tab's session with no socket, for tests and benches that boot a tab's feeds in process.

Besides keeping the frames, it joins them the way the browser does: the
space store (``set_rows``, ``drop_rows``, ``tree.*`` on ``space``), each
slot's node (``shell/slots/<slot>``, the explorer's
``explorer.*`` among it), the desks and the planes tree. Every ordered list
is applied change by change, as the browser keeps it.
"""

from __future__ import annotations

from nustd.ui.core import OP_NOTIFY, Frame, WsSession


__all__ = ["SPACE", "FakeSession", "applied"]


#: Where the SpaceRef node sits.
SPACE = ("space",)

#: Where the ShellRef node sits.
SHELL = ("shell",)


def applied(held: list[str], op: str, w: dict) -> list[str]:
    """One change of an ordered list applied as the browser applies it: ``insert``, ``remove``, ``clear``."""
    if op == "clear":
        return []
    ids = list(w["ids"])
    kept = [i for i in held if i not in ids]
    if op == "remove":
        return kept
    after = w["after"]
    at = 0 if after == "" else kept.index(after) + 1
    return kept[:at] + ids + kept[at:]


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

    def watch(self, table: str, *keys: str, on: bool = True) -> None:
        """SpaceRef ``watch``: each key of ``table`` gets its first user (``on``), or loses its last."""
        for key in keys:
            self.space_event("watch", table=table, key=key, on=on)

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

    def rows(self, table: str) -> dict[str, dict]:
        """The space store's rows of ``table`` by key: upserts whole, drops applied."""
        out: dict[str, dict] = {}
        for w in self.writes_on(SPACE):
            if w.get("table") != table:
                continue
            if w["op"] == "set_rows":
                out.update(w["rows"])
            elif w["op"] == "drop_rows":
                for k in w["keys"]:
                    out.pop(k, None)
        return out

    def nodes(self) -> dict[str, dict]:
        """The space store's ``nodes`` rows by id."""
        return self.rows("nodes")

    def entries(self) -> dict[str, dict]:
        """The space store's ``entries`` rows by permalink."""
        return self.rows("entries")

    def runs(self) -> dict[str, dict]:
        """The space store's ``runs`` rows by run key."""
        return self.rows("runs")

    def dropped(self, table: str) -> set[str]:
        """Every key of ``table`` a ``drop_rows`` named and no later ``set_rows`` brought back."""
        gone: set[str] = set()
        for w in self.writes_on(SPACE):
            if w.get("table") != table:
                continue
            if w["op"] == "drop_rows":
                gone |= set(w["keys"])
            elif w["op"] == "set_rows":
                gone -= set(w["rows"])
        return gone

    def planes(self) -> dict[str, list[str]]:
        """Every parent's child planes, its ``tree.*`` changes applied in order. A cleared branch is left out."""
        out: dict[str, list[str]] = {}
        for w in self.writes_on(SPACE):
            op = w["op"]
            if op.startswith("tree.") and op != "tree.more":
                out[w["parent"]] = applied(out.get(w["parent"], []), op[len("tree.") :], w)
                if op == "tree.clear":
                    del out[w["parent"]]
        return out

    def more(self) -> dict[str, bool]:
        """Whether each parent holds child planes past its branch, the last ``tree.more`` for it."""
        return {w["parent"]: w["more"] for w in self.writes("tree.more", SPACE)}

    def desks(self) -> tuple[list[str], dict[str, dict]]:
        """The desks as the browser holds them: their order and each desk by id."""
        order: list[str] = []
        held: dict[str, dict] = {}
        for w in self.writes_on(("desks",)):
            op = w["op"]
            if op.startswith("desks."):
                order = applied(order, op[len("desks.") :], w)
            elif op == "set_desk":
                held[w["desk_id"]] = w["desk"]
            elif op == "drop_desk":
                held.pop(w["desk_id"], None)
        return order, held

    def held(self, slot: str) -> dict:
        """What slot ``slot``'s node holds: ``plane``, ``trail``, ``fallback``, ``run``, ``explorer``, ``cards``, ``more``."""
        out: dict = {"fallback": None, "cards": []}
        for w in self.writes_on(("shell", "slots", slot)):
            op = w["op"]
            if op == "set_slot":
                out["plane"], out["trail"] = w["plane"], w["trail"]
            elif op == "set_fallback":
                out["fallback"] = (
                    None if "fallback" in w else {"reason": w["reason"], "error": w["error"]}
                )
            elif op == "set_run":
                out["run"] = w["run"]
            elif op == "explorer.info":
                out["explorer"] = w["info"]
            elif op == "explorer.more":
                out["more"] = w["more"]
            elif op.startswith("explorer."):
                out["cards"] = applied(out["cards"], op[len("explorer.") :], w)
        return out

    def tree(self) -> dict[str, dict]:
        """The planes tree as the browser joins it: every listed plane with its branch's ``children``.

        Each plane carries its node row and its entry row (``/@<id>``),
        whichever the test watched. The space row (``space``) is there once
        its branch shipped.
        """
        nodes, entries, planes = self.nodes(), self.entries(), self.planes()
        out: dict[str, dict] = {}
        if "space" in planes:
            out["space"] = {"id": "space", "kind": "space", "children": planes["space"]}
        for ids in planes.values():
            for i in ids:
                row = {**nodes.get(i, {}), **entries.get(f"/@{i}", {})}
                out[i] = {"id": i, **row, "children": planes.get(i, [])}
        return out

    def writes_on(self, at: tuple[str, ...]) -> list[dict]:
        """Every tagged write on ``at``, in order."""
        return [
            f.payload
            for f in self.frames
            if tuple(f.ref) == at and isinstance(f.payload, dict) and "op" in f.payload
        ]
