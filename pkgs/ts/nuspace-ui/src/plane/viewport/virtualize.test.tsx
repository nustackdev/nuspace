// Viewport's virtualize: a windowed List's commands go through its list (a
// cell to its start, the bottom as the last cell at the end, the top as
// pixels), wait while the list is not there, and fall back to pixels for
// the bottom of an empty one; and the List keeps the rows of every cell it
// holds, once each, letting go as cells leave, as it turns off, and as it
// unmounts.

import type { WindowedListHandle } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot } from "react-dom/client";
import { describe, expect, it, vi } from "vitest";
import type { ScrollCommand } from "../base/ref";
import { box, fakeLayout } from "./viewport.testing";
import { applyWindowed, useKeptRows } from "./virtualize";

const kept = vi.hoisted(() => ({ keeps: [] as string[], releases: [] as string[] }));
vi.mock("../../space/store", () => ({
	keepRow: (id: string) => {
		kept.keeps.push(id);
		return () => kept.releases.push(id);
	},
}));

const cmd = (to: ScrollCommand["to"], cell = "", smooth = false): ScrollCommand => ({
	to,
	cell,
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

describe("applyWindowed", () => {
	const vp = () => {
		const el = document.createElement("div");
		fakeLayout(el);
		return el;
	};

	it("goes to a cell through the list, at the viewport's start", () => {
		const { list, calls } = fakeList(["a", "b"]);
		expect(applyWindowed(list, "b", vp(), cmd("cell", "a", true))).toBe(true);
		expect(calls).toEqual([["a", { align: "start", smooth: true }]]);
	});

	it("waits for a cell the list does not hold", () => {
		const { list } = fakeList(["a"]);
		expect(applyWindowed(list, "a", vp(), cmd("cell", "z"))).toBe(false);
	});

	it("waits while the list is not there", () => {
		expect(applyWindowed(null, "a", vp(), cmd("cell", "a"))).toBe(false);
	});

	it("goes to the bottom as the last cell at the viewport's end", () => {
		const { list, calls } = fakeList(["a", "b"]);
		expect(applyWindowed(list, "b", vp(), cmd("bottom"))).toBe(true);
		expect(calls).toEqual([["b", { align: "end", smooth: false }]]);
	});

	it("goes to the bottom of an empty list, or one not there, by pixels", () => {
		box.height = 500;
		expect(applyWindowed(fakeList([]).list, null, vp(), cmd("bottom"))).toBe(true);
		expect(box.top).toBe(400);
		box.top = 0;
		expect(applyWindowed(null, "a", vp(), cmd("bottom"))).toBe(true);
		expect(box.top).toBe(400);
	});

	it("goes to the top by pixels, never through the list", () => {
		box.height = 500;
		box.top = 300;
		const { list, calls } = fakeList(["a"]);
		expect(applyWindowed(list, "a", vp(), cmd("top"))).toBe(true);
		expect(box.top).toBe(0);
		expect(calls).toEqual([]);
	});
});

describe("useKeptRows", () => {
	function Keeper({ ids, on }: { ids: string[]; on: boolean }) {
		useKeptRows(ids, on);
		return null;
	}
	const setup = () => {
		kept.keeps.length = 0;
		kept.releases.length = 0;
		const root = createRoot(document.createElement("div"));
		return {
			draw: (ids: string[], on = true) => act(() => root.render(<Keeper ids={ids} on={on} />)),
			unmount: () => act(() => root.unmount()),
		};
	};

	it("keeps each id once while it is held, however the ids move", () => {
		const { draw, unmount } = setup();
		draw(["a", "b"]);
		draw(["b", "a"]);
		draw(["x", "a", "b"]);
		expect(kept.keeps).toEqual(["a", "b", "x"]);
		expect(kept.releases).toEqual([]);
		unmount();
	});

	it("lets an id go as it leaves", () => {
		const { draw, unmount } = setup();
		draw(["a", "b", "c"]);
		draw(["a", "c"]);
		expect(kept.releases).toEqual(["b"]);
		unmount();
	});

	it("keeps nothing while off, and lets every id go as it turns off", () => {
		const { draw, unmount } = setup();
		draw(["a"], false);
		expect(kept.keeps).toEqual([]);
		draw(["a", "b"]);
		draw(["a", "b"], false);
		expect(kept.releases.sort()).toEqual(["a", "b"]);
		unmount();
	});

	it("lets every id go on unmount, once", () => {
		const { draw, unmount } = setup();
		draw(["a", "b"]);
		unmount();
		expect(kept.releases.sort()).toEqual(["a", "b"]);
	});
});
