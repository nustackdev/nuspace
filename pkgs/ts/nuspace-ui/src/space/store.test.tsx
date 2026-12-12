// The space store's ops, and SpaceRef's sends: one node per id, every write
// keyed so many writers never collide, and every core op one watch gated
// event on the space node.

import { type NodeCtx, OPS, type TreeFrame } from "@nustackdev/ui-core";
import { flushOutbox, tree } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ask, canSend, placeNode, renameNode, send } from "./ref";
import { applySpaceOp, SPACE, SpaceRef, spaceNode, useSpaceNode } from "./store";
import { mountSpace, spaceOp } from "./testing";
import type { SpaceNode } from "./types";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const node = (id: string, extra: Record<string, unknown> = {}) => ({
	id,
	kind: "cell",
	name: id,
	title: "",
	icon: "",
	classes: [],
	system: false,
	parent: "p",
	...extra,
});

const nodes = (props: Record<string, unknown>) => props.nodes as Record<string, SpaceNode>;

describe("the space store's ops", () => {
	it("upserts nodes, the title its name when none is given", () => {
		const props: Record<string, unknown> = {};
		applySpaceOp(props, "set_nodes", { nodes: [node("a"), node("b", { title: "Bee" })] });
		expect(nodes(props).a).toMatchObject({ id: "a", kind: "cell", name: "a", title: "a" });
		expect(nodes(props).b.title).toBe("Bee");
	});

	it("keeps the object of a node that did not move, and of every other node", () => {
		const props: Record<string, unknown> = {};
		applySpaceOp(props, "set_nodes", { nodes: [node("a"), node("b")] });
		const { a, b } = nodes(props);
		const before = props.nodes;
		applySpaceOp(props, "set_nodes", { nodes: [node("a")] });
		expect(props.nodes).toBe(before);
		applySpaceOp(props, "set_nodes", { nodes: [node("a", { name: "renamed" })] });
		expect(nodes(props).a).not.toBe(a);
		expect(nodes(props).b).toBe(b);
	});

	it("keeps a shown cell's source when a row without one is sent", () => {
		const props: Record<string, unknown> = {};
		applySpaceOp(props, "set_nodes", { nodes: [node("a", { source: "x = 1", draws: true })] });
		applySpaceOp(props, "set_nodes", { nodes: [node("a", { name: "a2" })] });
		expect(nodes(props).a).toMatchObject({ name: "a2", source: "x = 1", draws: true });
	});

	it("drops nodes, marking them gone until they land again", () => {
		const props: Record<string, unknown> = {};
		applySpaceOp(props, "set_nodes", { nodes: [node("a")] });
		applySpaceOp(props, "drop_nodes", { ids: ["a"] });
		expect(nodes(props).a).toBeUndefined();
		expect(props.gone).toEqual({ a: true });
		applySpaceOp(props, "set_nodes", { nodes: [node("a")] });
		expect(props.gone).toEqual({});
	});

	it("drops a node of a kind it does not know, or with no id", () => {
		const props: Record<string, unknown> = {};
		applySpaceOp(props, "set_nodes", { nodes: [node(""), node("x", { kind: "lens" }), null] });
		expect(props.nodes).toBeUndefined();
	});

	it("keeps child planes by parent, and statuses by slot then id", () => {
		const props: Record<string, unknown> = {};
		applySpaceOp(props, "set_planes", { parent: "space", ids: ["a", "b"] });
		applySpaceOp(props, "set_planes", { parent: "a", ids: [] });
		expect(props.planes).toEqual({ space: ["a", "b"], a: [] });
		applySpaceOp(props, "set_status", { slot: "s1", id: "c", state: "failed", error: "boom" });
		applySpaceOp(props, "set_status", { slot: "s2", id: "c", state: "running" });
		applySpaceOp(props, "set_status", { slot: "s1", id: "d", state: "nonsense" });
		expect(props.status).toEqual({
			s1: {
				c: { cell_id: "c", state: "failed", error: "boom" },
				d: { cell_id: "d", state: "idle", error: null },
			},
			s2: { c: { cell_id: "c", state: "running", error: null } },
		});
	});

	it("takes the same op as its own frame or as a write naming it", () => {
		mountSpace();
		const ctx = (op: string): NodeCtx => ({
			send: () => {},
			path: SPACE,
			node: tree.getState().getIn(SPACE) as never,
			frame: { op, ref: SPACE } as TreeFrame,
			store: tree,
			update: (mutate: (p: Record<string, unknown>) => void) => {
				const props = { ...(tree.getState().getIn(SPACE)?.props ?? {}) };
				mutate(props);
				tree.getState().setProps(SPACE, props);
			},
		});
		SpaceRef.handlers?.set_nodes(ctx("set_nodes"), { nodes: [node("a")] });
		SpaceRef.handlers?.write(ctx("write"), { op: "set_nodes", nodes: [node("b")] });
		expect(spaceNode("a")?.id).toBe("a");
		expect(spaceNode("b")?.id).toBe("b");
		tree.getState().remove(SPACE);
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
		tree.getState().remove(SPACE);
	});
});

describe("SpaceRef's sends", () => {
	let sent: TreeFrame[] = [];
	beforeEach(() => {
		sent = [];
		tree.getState().setSender((f) => sent.push(f));
		mountSpace();
	});
	afterEach(() => {
		tree.getState().setSender(null);
		tree.getState().unwatchAll();
		tree.getState().setWatchAll(false);
		tree.getState().remove(SPACE);
	});

	it("sends nothing the server does not watch", () => {
		send("move", { id: "a", parent: "p" });
		flushOutbox();
		expect(sent).toEqual([]);
		expect(canSend("move")).toBe(false);
	});

	it("sends one event per core op on the space node, once watched", () => {
		tree.getState().watch(SPACE, "move");
		tree.getState().watch(SPACE, "transfer");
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
		tree.getState().setWatchAll(true);
		spaceOp("set_nodes", { nodes: [node("a")] });
		renameNode("a", "p", "notes");
		expect(spaceNode("a")).toMatchObject({ name: "notes", title: "notes" });
		flushOutbox();
		expect(sent.map((f) => f.payload)).toEqual([
			{ event: "rename", id: "a", parent: "p", name: "notes" },
		]);
	});

	it("asks under a token, and hands the answer to the asker once", () => {
		tree.getState().setWatchAll(true);
		const then = vi.fn();
		const token = ask("info", { id: "a", slot: "s1" }, then);
		flushOutbox();
		expect(sent.map((f) => f.payload)).toEqual([{ event: "info", id: "a", slot: "s1", token }]);
		spaceOp("answer", { token, value: { id: "a", cells: 3 } });
		spaceOp("answer", { token, value: { id: "a", cells: 4 } });
		expect(then).toHaveBeenCalledExactlyOnceWith({ id: "a", cells: 3 });
	});
});
