// The space store's ops, and SpaceRef's sends: one node per id, every write
// keyed so many writers never collide, and every core op one watch gated
// event on the space node.

import { type NodeCtx, OPS, type TreeFrame } from "@nustackdev/ui-core";
import { flushOutbox, register, tree } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { listIds } from "../core/lists";
import { ask, canSend, placeNode, renameNode, send } from "./ref";
import {
	branchPath,
	goneIn,
	holdShown,
	keepRow,
	nodePath,
	releaseShown,
	SPACE,
	SpaceRef,
	spaceNode,
	spaceStatus,
	useSpaceNode,
} from "./store";
import { mountSpace, spaceOp } from "./testing";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const node = (id: string, extra: Record<string, unknown> = {}) => ({
	id,
	kind: "plane",
	name: id,
	title: "",
	icon: "",
	classes: [],
	system: false,
	parent: "p",
	...extra,
});

const listen = (path: string[]) => {
	const heard = vi.fn();
	const off = tree.subscribe(path, heard);
	return { heard, off };
};

describe("the space store's ops", () => {
	beforeEach(() => mountSpace());
	afterEach(() => tree.remove([]));

	it("upserts nodes, the title its name when none is given", () => {
		spaceOp("set_nodes", { nodes: [node("a"), node("b", { title: "Bee" })] });
		expect(spaceNode("a")).toMatchObject({ id: "a", kind: "plane", name: "a", title: "a" });
		expect(spaceNode("b")?.title).toBe("Bee");
	});

	it("keeps the object of a node that did not move, and wakes only the readers of the one that did", () => {
		spaceOp("set_nodes", { nodes: [node("a"), node("b")] });
		const a = spaceNode("a");
		const b = spaceNode("b");
		const onA = listen(nodePath("a"));
		const onB = listen(nodePath("b"));
		spaceOp("set_nodes", { nodes: [node("a")] });
		expect(spaceNode("a")).toBe(a);
		expect(onA.heard).not.toHaveBeenCalled();
		spaceOp("set_nodes", { nodes: [node("a", { name: "renamed" })] });
		expect(spaceNode("a")).not.toBe(a);
		expect(spaceNode("b")).toBe(b);
		expect(onA.heard).toHaveBeenCalledTimes(1);
		expect(onB.heard).not.toHaveBeenCalled();
		onA.off();
		onB.off();
	});

	it("keeps a shown cell's source when a row without one is sent", () => {
		holdShown("s1", "a");
		const cell = (extra: Record<string, unknown>) => node("a", { kind: "cell", ...extra });
		spaceOp("set_nodes", { nodes: [cell({ source: "x = 1", draws: true })] });
		spaceOp("set_nodes", { nodes: [cell({ name: "a2" })] });
		expect(spaceNode("a")).toMatchObject({ name: "a2", source: "x = 1", draws: true });
		releaseShown("s1", "a");
	});

	it("keeps no cell row a frame does not show: one landing after its hide is let go", () => {
		spaceOp("set_nodes", { nodes: [node("late", { kind: "cell", source: "" })] });
		expect(spaceNode("late")).toBeNull();
	});

	it("drops nodes, marking them gone in each slot that shows them; only a frame's row brings one back", () => {
		holdShown("s1", "a");
		spaceOp("set_nodes", { nodes: [node("a", { source: "" })] });
		spaceOp("drop_nodes", { ids: ["a"] });
		expect(spaceNode("a")).toBeNull();
		expect(goneIn("s1")).toEqual(["a"]);
		expect(goneIn("s2")).toEqual([]);
		// A sourceless row (a sidebar's, a trail's) revives nothing.
		spaceOp("set_nodes", { nodes: [node("a")] });
		expect(goneIn("s1")).toEqual(["a"]);
		spaceOp("set_nodes", { nodes: [node("a", { source: "" })] });
		expect(goneIn("s1")).toEqual([]);
		releaseShown("s1", "a");
	});

	it("drops a node of a kind it does not know, or with no id", () => {
		spaceOp("set_nodes", { nodes: [node(""), node("x", { kind: "lens" }), null] });
		expect(spaceNode("")).toBeNull();
		expect(spaceNode("x")).toBeNull();
	});

	it("keeps child planes by parent, by change", () => {
		spaceOp("tree.insert", { parent: "space", ids: ["a", "b"], after: "" });
		spaceOp("tree.insert", { parent: "space", ids: ["c"], after: "a" });
		spaceOp("tree.remove", { parent: "space", ids: ["b"] });
		spaceOp("tree.more", { parent: "space", more: true });
		expect(listIds(branchPath("space"))).toEqual(["a", "c"]);
		expect(tree.getIn(branchPath("space"))?.props.more).toBe(true);
		spaceOp("tree.clear", { parent: "space" });
		expect(listIds(branchPath("space"))).toEqual([]);
		// A clear takes the branch's node: a closed branch keeps nothing.
		expect(tree.getIn(branchPath("space"))).toBeNull();
	});

	it("keeps statuses by slot then id, for shown ids only, and lets them go with the hide", () => {
		holdShown("s1", "c");
		holdShown("s2", "c");
		spaceOp("set_status", { slot: "s1", id: "c", state: "failed", error: "boom" });
		spaceOp("set_status", { slot: "s2", id: "c", state: "running" });
		spaceOp("set_status", { slot: "s1", id: "d", state: "running" });
		expect(spaceStatus("s1", "c")).toEqual({ cell_id: "c", state: "failed", error: "boom" });
		expect(spaceStatus("s2", "c")).toEqual({ cell_id: "c", state: "running", error: null });
		expect(spaceStatus("s1", "d")).toBeNull();
		releaseShown("s1", "c");
		expect(spaceStatus("s1", "c")).toBeNull();
		expect(spaceStatus("s2", "c")).not.toBeNull();
		releaseShown("s2", "c");
	});

	it("lets a cell's row go once no slot shows it", () => {
		holdShown("s1", "c");
		spaceOp("set_nodes", {
			nodes: [node("c", { kind: "cell", source: "" }), node("p", { kind: "plane" })],
		});
		releaseShown("s1", "c");
		expect(spaceNode("c")).toBeNull();
		expect(spaceNode("p")).not.toBeNull();
	});

	describe("keepRow", () => {
		const cell = (id: string, extra: Record<string, unknown> = {}) =>
			node(id, { kind: "cell", source: "", ...extra });

		it("keeps a cell's last row past its hide, and lets it go with the release", () => {
			holdShown("s1", "c");
			spaceOp("set_nodes", { nodes: [cell("c", { source: "x = 1" })] });
			const release = keepRow("c");
			releaseShown("s1", "c");
			expect(spaceNode("c")).toMatchObject({ id: "c", source: "x = 1" });
			release();
			expect(spaceNode("c")).toBeNull();
		});

		it("keeps the row while a slot still shows it, whatever the release", () => {
			holdShown("s1", "c");
			spaceOp("set_nodes", { nodes: [cell("c")] });
			const release = keepRow("c");
			release();
			expect(spaceNode("c")).not.toBeNull();
			releaseShown("s1", "c");
			expect(spaceNode("c")).toBeNull();
		});

		it("counts its keepers: the row goes with the last release", () => {
			holdShown("s1", "c");
			spaceOp("set_nodes", { nodes: [cell("c")] });
			const one = keepRow("c");
			const two = keepRow("c");
			releaseShown("s1", "c");
			one();
			expect(spaceNode("c")).not.toBeNull();
			two();
			expect(spaceNode("c")).toBeNull();
		});

		it("releases once: a second call does not undo another keeper", () => {
			holdShown("s1", "c");
			spaceOp("set_nodes", { nodes: [cell("c")] });
			const one = keepRow("c");
			const two = keepRow("c");
			releaseShown("s1", "c");
			one();
			one();
			expect(spaceNode("c")).not.toBeNull();
			two();
			expect(spaceNode("c")).toBeNull();
		});

		it("takes a row that lands for a kept cell no slot shows, and updates it", () => {
			const release = keepRow("c");
			spaceOp("set_nodes", { nodes: [cell("c", { name: "one" })] });
			spaceOp("set_nodes", { nodes: [cell("c", { name: "two" })] });
			expect(spaceNode("c")?.name).toBe("two");
			release();
			expect(spaceNode("c")).toBeNull();
		});

		it("shows a kept row again at once: a new show finds it in place", () => {
			holdShown("s1", "c");
			spaceOp("set_nodes", { nodes: [cell("c", { source: "x = 1" })] });
			const release = keepRow("c");
			releaseShown("s1", "c");
			holdShown("s2", "c");
			expect(spaceNode("c")?.source).toBe("x = 1");
			release();
			expect(spaceNode("c")).not.toBeNull();
			releaseShown("s2", "c");
			expect(spaceNode("c")).toBeNull();
		});

		it("never outlives a drop: a deleted cell's row goes though kept", () => {
			const release = keepRow("c");
			spaceOp("set_nodes", { nodes: [cell("c")] });
			spaceOp("drop_nodes", { ids: ["c"] });
			expect(spaceNode("c")).toBeNull();
			release();
			expect(spaceNode("c")).toBeNull();
		});

		it("never drops a plane's row on release", () => {
			spaceOp("set_nodes", { nodes: [node("p")] });
			keepRow("p")();
			expect(spaceNode("p")).not.toBeNull();
		});

		it("sends nothing to the server", () => {
			const sent: TreeFrame[] = [];
			tree.setSender((f) => sent.push(f));
			tree.setWatchAll(true);
			holdShown("s1", "c");
			spaceOp("set_nodes", { nodes: [cell("c")] });
			const release = keepRow("c");
			releaseShown("s1", "c");
			release();
			tree.setSender(null);
			tree.setWatchAll(false);
			expect(sent).toEqual([]);
		});
	});

	it("takes the same op as its own frame or as a write naming it", () => {
		mountSpace();
		const ctx = (op: string): NodeCtx => ({
			send: () => {},
			path: SPACE,
			node: tree.getIn(SPACE) as never,
			frame: { op, ref: SPACE } as TreeFrame,
			store: tree,
			update: (mutate: (p: Record<string, unknown>) => void) => {
				const props = { ...(tree.getIn(SPACE)?.props ?? {}) };
				mutate(props);
				tree.setProps(SPACE, props);
			},
		});
		SpaceRef.handlers?.set_nodes(ctx("set_nodes"), { nodes: [node("a")] });
		SpaceRef.handlers?.write(ctx("write"), { op: "set_nodes", nodes: [node("b")] });
		expect(spaceNode("a")?.id).toBe("a");
		expect(spaceNode("b")?.id).toBe("b");
	});
});

describe("a node's reader", () => {
	it("re-renders on its own node and on no other", () => {
		mountSpace();
		spaceOp("set_nodes", { nodes: [node("a"), node("b")] });
		const seen = vi.fn();
		function Reader() {
			seen(useSpaceNode("a")?.name);
			return null;
		}
		const root = createRoot(document.createElement("div"));
		act(() => root.render(<Reader />));
		expect(seen).toHaveBeenCalledTimes(1);
		act(() => spaceOp("set_nodes", { nodes: [node("b", { name: "b2" })] }));
		expect(seen).toHaveBeenCalledTimes(1);
		act(() => spaceOp("set_nodes", { nodes: [node("a", { name: "a2" })] }));
		expect(seen).toHaveBeenLastCalledWith("a2");
		act(() => root.unmount());
		tree.remove(SPACE);
	});
});

describe("SpaceRef's sends", () => {
	let sent: TreeFrame[] = [];
	beforeEach(() => {
		sent = [];
		tree.setSender((f) => sent.push(f));
		mountSpace();
	});
	afterEach(() => {
		tree.setSender(null);
		tree.unwatchAll();
		tree.setWatchAll(false);
		tree.remove(SPACE);
	});

	it("sends nothing the server does not watch", () => {
		send("move", { id: "a", parent: "p" });
		flushOutbox();
		expect(sent).toEqual([]);
		expect(canSend("move")).toBe(false);
	});

	it("sends one event per core op on the space node, once watched", () => {
		tree.watch(SPACE, "move");
		tree.watch(SPACE, "transfer");
		placeNode("a", "p", "p", { before: "b" });
		placeNode("a", "p", "q");
		flushOutbox();
		expect(sent).toEqual([
			{
				op: OPS.notify,
				ref: SPACE,
				payload: { event: "move", id: "a", parent: "p", before: "b" },
			},
			{ op: OPS.notify, ref: SPACE, payload: { event: "transfer", id: "a", parent: "p", to: "q" } },
		]);
	});

	it("renames at once in the store, then sends the rename", () => {
		tree.setWatchAll(true);
		spaceOp("set_nodes", { nodes: [node("a")] });
		renameNode("a", "p", "notes");
		expect(spaceNode("a")).toMatchObject({ name: "notes", title: "notes" });
		flushOutbox();
		expect(sent.map((f) => f.payload)).toEqual([
			{ event: "rename", id: "a", parent: "p", name: "notes" },
		]);
	});

	it("asks under a token, and hands the answer to the asker once", () => {
		tree.setWatchAll(true);
		const then = vi.fn();
		ask("info", { id: "a", slot: "s1" }, then);
		flushOutbox();
		const token = (sent[0].payload as { token: string }).token;
		expect(sent.map((f) => f.payload)).toEqual([{ event: "info", id: "a", slot: "s1", token }]);
		spaceOp("answer", { token, value: { id: "a", cells: 3 } });
		spaceOp("answer", { token, value: { id: "a", cells: 4 } });
		expect(then).toHaveBeenCalledExactlyOnceWith({ id: "a", cells: 3 });
	});

	it("tells an ask still waiting when the session ends, and keeps no answer", () => {
		tree.setWatchAll(true);
		register("SpaceRef", SpaceRef);
		const then = vi.fn();
		ask("targets", {}, then);
		tree.remove([]);
		expect(then).toHaveBeenCalledExactlyOnceWith(undefined);
	});

	it("answers an ask nobody listens to at once with nothing, and keeps no waiter", () => {
		const then = vi.fn();
		ask("targets", {}, then);
		expect(then).toHaveBeenCalledExactlyOnceWith(undefined);
		flushOutbox();
		expect(sent).toEqual([]);
		// A stray answer later finds no one.
		spaceOp("answer", { token: "t1", value: {} });
		expect(then).toHaveBeenCalledOnce();
	});
});
