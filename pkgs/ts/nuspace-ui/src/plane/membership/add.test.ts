// Membership add, alone: where a new cell goes for each arrangement. Under
// Layout the PlaneRef's `membership.add` with the whole rows and the token
// seated in place; under List, or none, a SpaceRef `create` anchored on its
// neighbour.

import { OPS, type TreeFrame } from "@nustackdev/ui-core";
import { tree, unbatch } from "@nustackdev/ui-kit";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { mountSpace } from "../../space/testing";
import { plainLayout } from "../arrangement/layout/model";
import type { LayoutRow } from "../base/types";
import { MEMBERSHIP } from "../base/wire";
import { addAnchor, addCell } from "./add";

const PATH = ["shell", "ui", "p1", "p1"];
const one = (cell: string): LayoutRow => ({ kind: "cell", cell });
const plain = (...ids: string[]) => plainLayout(ids.map((id) => ({ id })));
const STRIP: LayoutRow[] = [
	one("a"),
	{
		kind: "strip",
		columns: [
			{ cells: ["b", "c"], share: 0.5 },
			{ cells: ["d"], share: 0.5 },
		],
	},
];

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
	tree.setSender((f) => sent.push(f));
	tree.setWatchAll(true);
});

afterEach(() => {
	tree.remove(["space"]);
	tree.setSender(null);
	tree.setWatchAll(false);
});

describe("addAnchor", () => {
	it("is after the cell named", () => {
		expect(addAnchor(["a", "b"], "b")).toEqual({ after: "b" });
		expect(addAnchor(["a", "b"], "a")).toEqual({ after: "a" });
	});

	it("is before the first for the top, and nothing on an empty plane", () => {
		expect(addAnchor(["a", "b"], null)).toEqual({ before: "a" });
		expect(addAnchor([], null)).toEqual({});
	});

	it("trusts the cell named even when the order does not hold it yet", () => {
		expect(addAnchor([], "x")).toEqual({ after: "x" });
	});
});

describe("under Layout", () => {
	const add = (layout: LayoutRow[], token: string, after: string | null, spec = "") =>
		addCell(PATH, "p1", "layout", layout, { token, spec, after });

	it("sends the PlaneRef's membership.add with the whole rows, the token after its cell", () => {
		add(plain("a", "b"), "t1", "a", "nuverse.prose");
		expect(events()).toEqual([
			[
				"shell/ui/p1/p1",
				MEMBERSHIP.add,
				{ token: "t1", at: [one("a"), one("t1"), one("b")], spec: "nuverse.prose" },
			],
		]);
	});

	it("seats the token at the top for none, and leaves out an empty spec", () => {
		add(plain("a"), "t1", null);
		add([], "t2", null);
		expect(events()).toEqual([
			["shell/ui/p1/p1", MEMBERSHIP.add, { token: "t1", at: [one("t1"), one("a")] }],
			["shell/ui/p1/p1", MEMBERSHIP.add, { token: "t2", at: [one("t2")] }],
		]);
	});

	it("seats the token in a strip's column under its cell", () => {
		add(STRIP, "t1", "b");
		const [, , fields] = events()[0] as [string, string, { at: LayoutRow[] }];
		expect(fields.at[1]).toEqual({
			kind: "strip",
			columns: [
				{ cells: ["b", "t1", "c"], share: 0.5 },
				{ cells: ["d"], share: 0.5 },
			],
		});
	});

	it("never sends a SpaceRef create", () => {
		add(plain("a"), "t1", "a");
		expect(events().every(([path]) => path !== "space")).toBe(true);
	});
});

describe.each(["list", null] as const)("under %s", (arrangement) => {
	const add = (layout: LayoutRow[], token: string, after: string | null, spec = "") =>
		addCell(PATH, "p1", arrangement, layout, { token, spec, after });

	it("sends one SpaceRef create, anchored after its cell or before the first", () => {
		add(plain("a", "b"), "t1", "b", "nuverse.prose");
		add(plain("a", "b"), "t2", null);
		add([], "t3", null);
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

	it("anchors the top before the first in reading order, a strip's too", () => {
		add([STRIP[1], STRIP[0]], "t1", null);
		expect(events()).toEqual([
			["space", "create", { token: "t1", parent: "p1", kind: "cell", before: "b" }],
		]);
	});
});
