// The planes tree as the space store feeds it: entry and node rows and
// `tree.*` branches kept apart, joined into the flat tree the sidebar walks,
// each listed plane's rows held while the join follows it.

import { tree } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot } from "react-dom/client";
import { describe, expect, it, vi } from "vitest";
import { listIds } from "../core/lists";
import type { PlaneTree } from "../sidebar/types";
import { branchPath, planeKey, planeNode, watches, watchesRow } from "./store";
import { mountSpace, type Seed, seedNodes, spaceOp } from "./testing";
import { joinPlanes, usePlaneTree, usePlaneTreeLoaded } from "./tree";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const node = (id: string, parent = "space", name = id): Seed => ({
	id,
	kind: "plane",
	name,
	icon: "",
	classes: ["web"],
	system: false,
	parent,
});

/** A store, fed op by op, and the tree joined off it after each, as the live join reads it. */
function feeder() {
	tree.remove([]);
	mountSpace();
	let joined: PlaneTree = {};
	const branches: Record<string, string[]> = {};
	const join = () => {
		joined = joinPlanes(planeNode, { ...branches }, joined);
		return joined;
	};
	return {
		nodes: (...raw: Seed[]) => {
			seedNodes(raw);
			return join();
		},
		planes: (parent: string, ids: string[]) => {
			spaceOp("tree.clear", { parent });
			spaceOp("tree.insert", { parent, ids, after: "" });
			branches[parent] = listIds(branchPath(parent));
			return join();
		},
		drop: (...ids: string[]) => {
			spaceOp("drop_rows", { table: "entries", keys: ids.map(planeKey) });
			return join();
		},
	};
}

describe("the planes tree", () => {
	it("roots on the space row once the top branch lands", () => {
		const f = feeder();
		f.nodes(node("a"), node("b"));
		expect(f.planes("a", []).space).toBeUndefined();
		const tree = f.planes("space", ["a", "b"]);
		expect(tree.space).toMatchObject({ kind: "space", parent: "space", children: ["a", "b"] });
		expect(tree.a).toMatchObject({ title: "a", name: "a", parent: "space", children: [] });
	});

	it("joins a branch that landed before its parent's row", () => {
		const f = feeder();
		f.planes("a", ["c"]);
		f.nodes(node("c", "a"));
		f.nodes(node("a"));
		const tree = f.planes("space", ["a"]);
		expect(tree.a.children).toEqual(["c"]);
		expect(tree.c.parent).toBe("a");
	});

	it("keeps every row that did not move, and the whole tree when nothing did", () => {
		const f = feeder();
		f.nodes(node("a"), node("b"));
		let tree = f.planes("space", ["a", "b"]);
		const b = tree.b;
		tree = f.planes("space", ["b", "a"]);
		expect(tree.space.children).toEqual(["b", "a"]);
		expect(tree.b).toBe(b);
		tree = f.nodes(node("a", "space", "renamed"));
		expect(tree.a.title).toBe("renamed");
		expect(tree.b).toBe(b);
		// A cell's write moves no plane: the same tree.
		expect(f.nodes({ ...node("x", "a"), kind: "cell" })).toBe(tree);
	});

	it("drops a row no branch lists, and a node that went", () => {
		const f = feeder();
		f.nodes(node("a"), node("b"));
		f.planes("space", ["a", "b"]);
		// b moves under a: both branches ship again, its node with its new parent.
		f.planes("a", ["b"]);
		f.nodes(node("b", "a"));
		let tree = f.planes("space", ["a"]);
		expect(tree.b.parent).toBe("a");
		expect(tree.a.children).toEqual(["b"]);
		tree = f.drop("b");
		expect(tree.b).toBeUndefined();
	});

	it("reads a dot-named plane as hidden", () => {
		const f = feeder();
		f.nodes(node(".svc"));
		expect(f.planes("space", [".svc"])[".svc"].hidden).toBe(true);
	});
});

describe("the live planes tree", () => {
	it("wakes on a branch op and a listed plane's row, never on a cell's write", () => {
		tree.remove([]);
		mountSpace();
		seedNodes([node("a"), node("b")]);
		spaceOp("tree.insert", { parent: "space", ids: ["a", "b"], after: "" });
		const seen = vi.fn();
		function Reader() {
			seen(Object.keys(usePlaneTree()).sort().join(","));
			return null;
		}
		const root = createRoot(document.createElement("div"));
		act(() => root.render(<Reader />));
		expect(seen).toHaveBeenLastCalledWith("a,b,space");
		// Each listed plane's rows are held while the join follows it.
		expect(watchesRow("entries", planeKey("a"))).toBe(true);
		expect(watchesRow("nodes", "b")).toBe(true);
		const renders = seen.mock.calls.length;
		act(() => seedNodes([{ ...node("x", "a"), kind: "cell" }]));
		expect(seen).toHaveBeenCalledTimes(renders);
		act(() => spaceOp("tree.insert", { parent: "a", ids: ["c"], after: "" }));
		act(() => seedNodes([node("c", "a")]));
		expect(seen).toHaveBeenLastCalledWith("a,b,c,space");
		act(() => root.unmount());
		expect(watchesRow("nodes", "a")).toBe(false);
		watches.reset();
		tree.remove([]);
	});

	it("joins again only the branch a change is about, and lets a closed branch go", () => {
		tree.remove([]);
		mountSpace();
		seedNodes([node("a"), node("b"), node("c", "a")]);
		spaceOp("tree.insert", { parent: "space", ids: ["a", "b"], after: "" });
		spaceOp("tree.insert", { parent: "a", ids: ["c"], after: "" });
		let now: PlaneTree = {};
		function Reader() {
			now = usePlaneTree();
			return null;
		}
		const root = createRoot(document.createElement("div"));
		act(() => root.render(<Reader />));
		const { space, b, c } = now;
		act(() => seedNodes([node("c", "a", "renamed")]));
		expect(now.c.title).toBe("renamed");
		expect(now.c).not.toBe(c);
		expect(now.space).toBe(space);
		expect(now.b).toBe(b);
		act(() => spaceOp("tree.clear", { parent: "a" }));
		expect(now.c).toBeUndefined();
		expect(now.a.children).toEqual([]);
		expect(now.b).toBe(b);
		act(() => root.unmount());
		watches.reset();
		tree.remove([]);
	});

	it("hears the first plane landing in a branch opened empty, and an empty space as loaded", () => {
		tree.remove([]);
		mountSpace();
		let now: PlaneTree = {};
		let loaded = false;
		function Reader() {
			now = usePlaneTree();
			loaded = usePlaneTreeLoaded();
			return null;
		}
		const root = createRoot(document.createElement("div"));
		act(() => root.render(<Reader />));
		expect(loaded).toBe(false);
		// What the server ships for an empty branch: a clear and `more`, no insert.
		const openEmpty = (parent: string) => {
			act(() => spaceOp("tree.clear", { parent }));
			act(() => spaceOp("tree.more", { parent, more: false }));
		};
		openEmpty("space");
		expect(loaded).toBe(true);
		expect(now.space.children).toEqual([]);
		act(() => seedNodes([node("a"), node("c", "a")]));
		act(() => spaceOp("tree.insert", { parent: "space", ids: ["a"], after: "" }));
		expect(now.space.children).toEqual(["a"]);
		openEmpty("a");
		expect(now.a.children).toEqual([]);
		act(() => spaceOp("tree.insert", { parent: "a", ids: ["c"], after: "" }));
		expect(now.a.children).toEqual(["c"]);
		expect(now.c?.parent).toBe("a");
		// Emptied and filled again, still heard.
		act(() => spaceOp("tree.remove", { parent: "a", ids: ["c"] }));
		expect(now.a.children).toEqual([]);
		act(() => spaceOp("tree.insert", { parent: "a", ids: ["c"], after: "" }));
		expect(now.a.children).toEqual(["c"]);
		act(() => root.unmount());
		watches.reset();
		tree.remove([]);
	});
});
