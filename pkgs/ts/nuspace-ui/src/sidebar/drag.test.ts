import { describe, expect, it } from "vitest";
import { cellProp, inProp, type ListedCell, ROOT } from "../core/wire";
import {
	bandAt,
	type DropTarget,
	dropMove,
	edgeHolds,
	isUnder,
	moveHint,
	seamTarget,
} from "./drag";
import { type CellRow, treeRows } from "./tree";

const look = (name: string, inside = false, fixed = false): ListedCell => ({
	name,
	icon: "",
	kind: "page",
	spec: "",
	inside,
	fixed,
});

// home, a (with a1, a2), b at the top.
const props = {
	[inProp(ROOT)]: { cells: ["home", "a", "b"], more: false },
	[inProp("a")]: { cells: ["a1", "a2"], more: false },
	[cellProp("home")]: look("home"),
	[cellProp("a")]: look("a", true),
	[cellProp("a1")]: look("a1"),
	[cellProp("a2")]: look("a2"),
	[cellProp("b")]: look("b"),
};
const shown = (of: Record<string, unknown>, ...unfolded: string[]) =>
	treeRows(of, new Set(unfolded)).filter((r): r is CellRow => "id" in r);

const rows = shown(props, "a");
const row = (id: string) => rows.find((r) => r.id === id) as CellRow;
const move = (id: string, target: DropTarget, of: Record<string, unknown> = props) =>
	dropMove(
		of,
		id,
		target,
		rows.find((r) => r.id === target.key),
	);

describe("a drop in the tree", () => {
	it("lands before, after, into, and at the end", () => {
		expect(move("b", { key: "home", edge: "before" })).toEqual({ into: ROOT, before: "home" });
		expect(move("b", { key: "a1", edge: "after" })).toEqual({ into: "a", before: "a2" });
		expect(move("b", { key: "a2", edge: "after" })).toEqual({ into: "a", before: "" });
		expect(move("b", { key: "a2", edge: "into" })).toEqual({ into: "a2", before: "" });
		// After an open row with children showing is its first child.
		expect(move("b", { key: "a", edge: "after" })).toEqual({ into: "a", before: "a1" });
		expect(move("a1", { key: "", edge: "after" })).toEqual({ into: ROOT, before: "" });
	});

	it("moves nothing where the row is already", () => {
		expect(move("a", { key: "home", edge: "after" })).toBeNull();
		expect(move("home", { key: "a", edge: "before" })).toBeNull();
		expect(move("a1", { key: "a", edge: "after" })).toBeNull();
		expect(move("a2", { key: "a", edge: "into" })).toBeNull();
		expect(move("b", { key: "", edge: "after" })).toBeNull();
	});

	it("goes after those that don't show, and says so", () => {
		const long = { ...props, [inProp("a")]: { cells: ["a1", "a2"], more: true } };
		const after: DropTarget = { key: "a2", edge: "after", sibling: true };
		const last = { into: "a", before: "" };
		expect(move("b", after, long)).toEqual(last);
		expect(moveHint(long, ROOT, after, last).label).toBe("Move to the end");
		// Not where the last that shows is already, though more come after it.
		expect(move("a2", { key: "a1", edge: "after" }, long)).toBeNull();
		expect(move("a2", { key: "a", edge: "into" }, long)).toEqual(last);
	});

	it("says where it goes: back here, inside another, or the top", () => {
		const hint = (id: string, target: DropTarget, into: string) =>
			moveHint(props, row(id).parent ?? ROOT, target, { into, before: "" });
		const at: DropTarget = { key: "a", edge: "into" };
		expect(hint("a1", at, "a").label).toBe("Move here");
		expect(hint("b", at, "a")).toEqual({ label: "Move inside", icon: "inside" });
		expect(hint("a1", { key: "", edge: "after" }, ROOT).label).toBe("Move to top level");
	});

	it("knows a row in its own subtree", () => {
		expect(isUnder(rows, "a", "a")).toBe(true);
		expect(isUnder(rows, "a1", "a")).toBe(true);
		expect(isUnder(rows, "b", "a")).toBe(false);
		expect(isUnder(rows, "", "a")).toBe(false);
	});

	it("takes all inside a fixed row as fixed", () => {
		const fixed = shown({ ...props, [cellProp("a")]: look("a", true, true) }, "a");
		expect(fixed.filter((r) => r.fixed).map((r) => r.id)).toEqual(["a", "a1", "a2"]);
	});
});

describe("the gaps between rows", () => {
	// home, a, a1, a2, b: gap 4 is between a2 (depth 1) and b (depth 0).
	it("cuts a row 20 / 60 / 20", () => {
		expect(bandAt(5, 28)).toBe("before");
		expect(bandAt(6, 28)).toBe("into");
		expect(bandAt(22, 28)).toBe("into");
		expect(bandAt(23, 28)).toBe("after");
	});

	it("takes an edge once rested, or while the line is on the gap it names", () => {
		expect(edgeHolds("before", 3, false, null)).toBe("into");
		expect(edgeHolds("before", 3, true, null)).toBe("before");
		// Down from row 2's bottom edge into row 3's top: the same gap 3.
		expect(edgeHolds("before", 3, false, 3)).toBe("before");
		expect(edgeHolds("after", 3, false, 3)).toBe("into");
		expect(edgeHolds("into", 3, true, 3)).toBe("into");
	});

	it("between depths, takes the depth asked for as far as the gap allows", () => {
		// Deep: after a2, in a.
		const deep = seamTarget(rows, 4, 1);
		expect(deep).toEqual({ target: { key: "a2", edge: "after", sibling: true }, depth: 1 });
		expect(move("home", deep.target)).toEqual({ into: "a", before: "" });
		// Out: before b, at the top.
		const out = seamTarget(rows, 4, 0);
		expect(out).toEqual({ target: { key: "b", edge: "before" }, depth: 0 });
		expect(move("home", out.target)).toEqual({ into: ROOT, before: "b" });
		// Asked deeper or shallower than the gap allows: clamped.
		expect(seamTarget(rows, 4, 5).depth).toBe(1);
		expect(seamTarget(rows, 4, -3).depth).toBe(0);
	});

	it("under the last row, climbs out of it to the depth asked for", () => {
		// Under a2 with nothing below: depth 0 is after a, not after a2.
		const top = seamTarget(rows.slice(0, 4), 4, 0);
		expect(top.target).toEqual({ key: "a", edge: "after", sibling: true });
		expect(move("home", top.target)).toEqual({ into: ROOT, before: "b" });
	});

	it("under an open row with children showing, only its first child", () => {
		expect(seamTarget(rows, 2, 0)).toEqual({ target: { key: "a", edge: "after" }, depth: 1 });
	});
});
