// Membership remove, alone: one SpaceRef `remove` for the cells, whatever
// the arrangement, and nothing for none.

import { OPS, type TreeFrame } from "@nustackdev/ui-core";
import { tree, unbatch } from "@nustackdev/ui-kit";
import { afterEach, beforeEach, expect, it } from "vitest";
import { mountSpace } from "../../space/testing";
import { removeCells } from "./remove";

let sent: TreeFrame[] = [];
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

it("sends the cells as one SpaceRef remove under their plane", () => {
	removeCells("p1", ["a", "b"]);
	expect(events()).toEqual([["space", "remove", { ids: ["a", "b"], parent: "p1" }]]);
});

it("sends nothing for no cells", () => {
	removeCells("p1", []);
	expect(events()).toEqual([]);
});

it("sends a copy: the caller's list may change after", () => {
	const ids = ["a"];
	removeCells("p1", ids);
	ids.push("b");
	expect(events()).toEqual([["space", "remove", { ids: ["a"], parent: "p1" }]]);
});
