// Where a plane's writes go: the arrangement picks. Under Layout a reorder
// is the PlaneRef's `layout` event with the whole rows and an add is its
// `add` with the token in place; under List a reorder is a SpaceRef `move`
// per cell out of place and an add a SpaceRef `create` anchored on its
// neighbour. Remove and transfer are SpaceRef either way.

import { OPS, type TreeFrame } from "@nustackdev/ui-core";
import { tree, unbatch } from "@nustackdev/ui-kit";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { mountSpace } from "../space/testing";
import { plainLayout } from "./layout/model";
import type { LayoutRow } from "./types";
import { arrangementOf, movesTo, planeWrites } from "./writes";

const PATH = ["shell", "ui", "p1", "p1"];
const one = (cell: string): LayoutRow => ({ kind: "cell", cell });
const plain = (...ids: string[]) => plainLayout(ids.map((id) => ({ id })));

let sent: TreeFrame[] = [];
/** The events sent, as `[path, event, fields]`. */
const events = () =>
	unbatch(sent)
		.filter((f) => f.op === OPS.notify)
		.map((f) => {
			const { event, ...fields } = f.payload as Record<string, unknown>;
			return [f.ref.join("/"), event, fields];
		});

beforeEach(() => {
	sent = [];
	mountSpace();
	tree.getState().setSender((f) => sent.push(f));
	tree.getState().setWatchAll(true);
});

afterEach(() => {
	tree.getState().remove(["space"]);
	tree.getState().setSender(null);
	tree.getState().setWatchAll(false);
});

describe("the arrangement", () => {
	it("is Layout or List as the caps say, Layout over both, none for neither", () => {
		expect(arrangementOf(new Set(["layout", "edit"]))).toBe("layout");
		expect(arrangementOf(new Set(["list", "scrollbar"]))).toBe("list");
		expect(arrangementOf(new Set(["list", "layout"]))).toBe("layout");
		expect(arrangementOf(new Set(["edit"]))).toBeNull();
	});
});

describe("movesTo", () => {
	it("is nothing for the same order", () => {
		expect(movesTo(["a", "b", "c"], ["a", "b", "c"])).toEqual([]);
	});

	it("is one move for a cell or a block moved one step", () => {
		expect(movesTo(["a", "b", "c"], ["a", "c", "b"])).toEqual([{ id: "c", after: "a" }]);
		expect(movesTo(["a", "b", "c", "d"], ["b", "c", "a", "d"])).toEqual([
			{ id: "b", before: "a" },
			{ id: "c", after: "b" },
		]);
		expect(movesTo(["a", "b", "c"], ["c", "a", "b"])).toEqual([{ id: "c", before: "a" }]);
	});

	it("anchors each move on the cell the new order puts before it", () => {
		const from = ["a", "b", "c", "d", "e"];
		const to = ["e", "c", "a", "d", "b"];
		let now = [...from];
		for (const m of movesTo(from, to)) {
			now = now.filter((id) => id !== m.id);
			const at = m.before ? now.indexOf(m.before) : now.indexOf(m.after ?? "") + 1;
			now.splice(at, 0, m.id);
		}
		expect(now).toEqual(to);
	});
});

describe("under Layout", () => {
	const writes = planeWrites(PATH, "p1", "layout");

	it("sends a reorder as the PlaneRef's layout, whole", () => {
		writes.arrange(plain("a", "b"), plain("b", "a"));
		expect(events()).toEqual([["shell/ui/p1/p1", "layout", { layout: [one("b"), one("a")] }]]);
	});

	it("sends an add to the prog with the token on its own row after its cell, the end too", () => {
		writes.create("t1", "nuverse.prose", "b", plain("a", "b"));
		writes.create("t2", "", null, plain("a"));
		expect(events()).toEqual([
			[
				"shell/ui/p1/p1",
				"add",
				{ token: "t1", at: [one("a"), one("b"), one("t1")], spec: "nuverse.prose" },
			],
			["shell/ui/p1/p1", "add", { token: "t2", at: [one("t2"), one("a")] }],
		]);
	});
});

describe("under List", () => {
	const writes = planeWrites(PATH, "p1", "list");

	it("sends a reorder as SpaceRef moves, never the layout", () => {
		writes.arrange(plain("a", "b", "c"), plain("a", "c", "b"));
		expect(events()).toEqual([["space", "move", { parent: "p1", id: "c", after: "a" }]]);
	});

	it("sends an add as a SpaceRef create, anchored after its cell or before the first", () => {
		writes.create("t1", "nuverse.prose", "b", plain("a", "b"));
		writes.create("t2", "", null, plain("a"));
		writes.create("t3", "", null, []);
		expect(events()).toEqual([
			[
				"space",
				"create",
				{ token: "t1", parent: "p1", kind: "cell", spec: "nuverse.prose", after: "b" },
			],
			["space", "create", { token: "t2", parent: "p1", kind: "cell", before: "a" }],
			["space", "create", { token: "t3", parent: "p1", kind: "cell" }],
		]);
	});
});

describe("either way", () => {
	it("removes and transfers through SpaceRef", () => {
		const writes = planeWrites(PATH, "p1", "layout");
		writes.remove(["a", "b"]);
		writes.transfer("a", "p2");
		expect(events()).toEqual([
			["space", "remove", { ids: ["a", "b"], parent: "p1" }],
			["space", "transfer", { id: "a", parent: "p1", to: "p2" }],
		]);
	});
});
