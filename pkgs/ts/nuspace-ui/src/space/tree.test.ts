// The planes tree as the space store feeds it: nodes and `set_planes`
// branches kept apart, joined into the flat tree the sidebar walks.

import { describe, expect, it } from "vitest";
import type { PlaneTree } from "../sidebar/types";
import { applySpaceOp } from "./store";
import { joinPlanes } from "./tree";
import type { SpaceNode } from "./types";

const node = (id: string, parent = "space", name = id) => ({
	id,
	kind: "plane",
	name,
	title: name.toUpperCase(),
	icon: "",
	classes: ["web"],
	system: false,
	parent,
});

/** A store, fed op by op, and the tree joined off it after each. */
function feeder() {
	const props: Record<string, unknown> = {};
	let tree: PlaneTree = {};
	const join = () => {
		tree = joinPlanes(
			(props.nodes as Record<string, SpaceNode>) ?? {},
			(props.planes as Record<string, string[]>) ?? {},
			tree,
		);
		return tree;
	};
	return {
		nodes: (...raw: unknown[]) => {
			applySpaceOp(props, "set_nodes", { nodes: raw });
			return join();
		},
		planes: (parent: string, ids: string[]) => {
			applySpaceOp(props, "set_planes", { parent, ids });
			return join();
		},
		drop: (...ids: string[]) => {
			applySpaceOp(props, "drop_nodes", { ids });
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
		expect(tree.a).toMatchObject({ title: "A", name: "a", parent: "space", children: [] });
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
		expect(tree.a.title).toBe("RENAMED");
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
