// The sidebar's tree as `set_branch` writes build it: rows and branches kept
// apart, joined into the flat tree the sidebar walks.

import { describe, expect, it } from "vitest";
import { applySidebarWrite } from "./state";
import type { PlaneTree } from "./types";

const row = (id: string, parent = "space", title = id.toUpperCase()) => ({
	id,
	kind: "plane",
	title,
	parent,
	spec: "",
	icon: "",
	system: false,
	hidden: title.startsWith("."),
});

function branch(
	props: Record<string, unknown>,
	parent: string,
	ids: string[],
	rows: unknown[] = [],
) {
	applySidebarWrite(props, { op: "set_branch", parent, ids, rows });
	return props.tree as PlaneTree;
}

describe("the sidebar's branches", () => {
	it("land a branch at a time, the top level setting loaded", () => {
		const props: Record<string, unknown> = {};
		const tree = branch(props, "space", ["a", "b"], [row("a"), row("b")]);
		expect(props.loaded).toBe(true);
		expect(tree.space.children).toEqual(["a", "b"]);
		expect(tree.space.parent).toBe("space");
		expect(tree.a).toMatchObject({ title: "A", parent: "space", children: [] });
	});

	it("join a branch landing before its parent's row", () => {
		const props: Record<string, unknown> = {};
		branch(props, "a", ["c"], [row("c", "a")]);
		expect(props.loaded).toBeUndefined();
		const tree = branch(props, "space", ["a"], [row("a")]);
		expect(tree.a.children).toEqual(["c"]);
		expect(tree.c.parent).toBe("a");
	});

	it("change only what a write carries: a reorder, a renamed row", () => {
		const props: Record<string, unknown> = {};
		branch(props, "space", ["a", "b"], [row("a"), row("b")]);
		let tree = branch(props, "space", ["b", "a"]);
		expect(tree.space.children).toEqual(["b", "a"]);
		const b = tree.b;
		tree = branch(props, "space", ["b", "a"], [row("a", "space", "Renamed")]);
		expect(tree.a.title).toBe("Renamed");
		expect(tree.b).toBe(b);
	});

	it("drop a row that left its branch, unless it landed under another first", () => {
		const props: Record<string, unknown> = {};
		branch(props, "space", ["a", "b"], [row("a"), row("b")]);
		branch(props, "a", [], []);
		// b moves under a: a's branch lands first, then root's without it.
		branch(props, "a", ["b"], [row("b", "a")]);
		let tree = branch(props, "space", ["a"]);
		expect(tree.b.parent).toBe("a");
		expect(tree.a.children).toEqual(["b"]);
		// A removed plane: gone from its branch, gone from the tree.
		tree = branch(props, "a", []);
		expect(tree.b).toBeUndefined();
	});

	it("show a closed branch empty", () => {
		const props: Record<string, unknown> = {};
		branch(props, "space", ["a"], [row("a")]);
		branch(props, "a", ["c"], [row("c", "a")]);
		const tree = branch(props, "a", []);
		expect(tree.a.children).toEqual([]);
		expect(tree.c).toBeUndefined();
	});
});
