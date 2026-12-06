// The desk screen's pure parts: panes in reading order and the counter.

import { describe, expect, it } from "vitest";
import type { Item } from "../../desk/model";
import { paneCount, paneIndexOf, panesOf } from "./model";

const link = (plane: string) => ({ original: { plane, params: {} } });

describe("panesOf", () => {
	it("reads a strip column by column, top to bottom", () => {
		const strip: Item = {
			id: "item01",
			kind: "strip",
			columns: [
				{
					panes: [
						{ share: 1, ...link("a") },
						{ share: 1, ...link("b") },
					],
				},
				{ panes: [{ share: 1, ...link("c") }] },
				{
					panes: [
						{ share: 1, ...link("d") },
						{ share: 1, ...link("e") },
					],
				},
			],
		};
		expect(panesOf(strip).map((p) => p.plane)).toEqual(["a", "b", "c", "d", "e"]);
	});

	it("shows a pane's recent over its original", () => {
		const strip: Item = {
			id: "item01",
			kind: "strip",
			columns: [
				{ panes: [{ share: 1, ...link("a"), recent: { plane: "z", params: { q: "1" } } }] },
			],
		};
		expect(panesOf(strip)).toEqual([{ plane: "z", params: { q: "1" } }]);
	});

	it("makes a plane item one pane", () => {
		const item: Item = { id: "item02", kind: "plane", ...link("solo") };
		expect(panesOf(item).map((p) => p.plane)).toEqual(["solo"]);
	});
});

describe("paneIndexOf", () => {
	const panes = ["a", "b", "c"].map((plane) => ({ plane, params: {} }));
	it("finds the focused pane's pane", () => {
		expect(paneIndexOf(panes, "c")).toBe(2);
	});
	it("falls back to the first pane", () => {
		expect(paneIndexOf(panes, "")).toBe(0);
		expect(paneIndexOf(panes, "gone")).toBe(0);
	});
});

describe("paneCount", () => {
	it("says n/m for a pager", () => {
		expect(paneCount(1, 3)).toBe("2/3");
	});
	it("says nothing for a single pane", () => {
		expect(paneCount(0, 1)).toBeNull();
	});
});
