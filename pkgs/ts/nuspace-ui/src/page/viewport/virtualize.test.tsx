// Viewport's virtualize: a windowed List's commands go through its list (a
// Block to its start, the bottom as the last Block at the end, the top as
// pixels), wait while the list is not there, and fall back to pixels for
// the bottom of an empty one.

import type { WindowedListHandle } from "@nustackdev/ui-kit";
import { describe, expect, it, vi } from "vitest";
import type { ScrollCommand } from "../../core/wire";
import { type DrawnRow, drawnRows } from "../layout/model";
import { box, fakeLayout } from "./viewport.testing";
import { applyWindowed } from "./virtualize";

const cmd = (to: ScrollCommand["to"], block = "", smooth = false): ScrollCommand => ({
	to,
	block,
	smooth,
	seq: "s",
});

function fakeList(known: string[]) {
	const calls: [string, unknown][] = [];
	const list: WindowedListHandle = {
		scrollToKey: (key, options) => {
			calls.push([String(key), options]);
			return known.includes(String(key));
		},
	};
	return { list, calls };
}

/** The rows as drawn: `bc` is a strip of two columns. */
const rows = (...each: string[]): DrawnRow[] =>
	drawnRows(
		each.map((ids) =>
			ids.length === 1
				? { kind: "block", block: ids }
				: { kind: "strip", columns: [...ids].map((id) => ({ blocks: [id], share: 0.5 })) },
		),
		[],
	);

describe("applyWindowed", () => {
	const vp = () => {
		const el = document.createElement("div");
		fakeLayout(el);
		return el;
	};

	it("goes to a Block through the list, at the viewport's start", () => {
		const { list, calls } = fakeList(["a", "b"]);
		expect(applyWindowed(list, rows("a", "b"), vp(), cmd("block", "a", true))).toBe(true);
		expect(calls).toEqual([["a", { align: "start", smooth: true }]]);
	});

	it("goes to a Block in a strip through its row, and then to the Block itself", async () => {
		const { list, calls } = fakeList(["a", "b"]);
		const el = vp();
		box.height = 900;
		expect(applyWindowed(list, rows("a", "bc"), el, cmd("block", "c"))).toBe(true);
		expect(calls).toEqual([["b", { align: "start", smooth: false }]]);
		// Its row lands a little later.
		const block = document.createElement("div");
		block.dataset.block = "c";
		block.getBoundingClientRect = () => new DOMRect(0, 250, 10, 10);
		el.append(block);
		await vi.waitFor(() => expect(box.top).toBe(250));
	});

	it("waits for a Block the list does not hold", () => {
		const { list } = fakeList(["a"]);
		expect(applyWindowed(list, rows("a"), vp(), cmd("block", "z"))).toBe(false);
	});

	it("waits while the list is not there", () => {
		expect(applyWindowed(null, rows("a"), vp(), cmd("block", "a"))).toBe(false);
	});

	it("goes to the bottom as the last Block at the viewport's end", () => {
		const { list, calls } = fakeList(["a", "b"]);
		expect(applyWindowed(list, rows("b"), vp(), cmd("bottom"))).toBe(true);
		expect(calls).toEqual([["b", { align: "end", smooth: false }]]);
	});

	it("goes to the bottom of an empty list, or one not there, by pixels", () => {
		box.height = 500;
		expect(applyWindowed(fakeList([]).list, [], vp(), cmd("bottom"))).toBe(true);
		expect(box.top).toBe(400);
		box.top = 0;
		expect(applyWindowed(null, rows("a"), vp(), cmd("bottom"))).toBe(true);
		expect(box.top).toBe(400);
	});

	it("goes to the top by pixels, never through the list", () => {
		box.height = 500;
		box.top = 300;
		const { list, calls } = fakeList(["a"]);
		expect(applyWindowed(list, rows("a"), vp(), cmd("top"))).toBe(true);
		expect(box.top).toBe(0);
		expect(calls).toEqual([]);
	});
});
