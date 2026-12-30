import { describe, expect, it } from "vitest";
import type { Link, Look, Params } from "../core/wire";
import {
	addTray,
	moveTray,
	NO_TRAYS,
	parseTrays,
	removeTray,
	retarget,
	type TrayState,
	withLook,
	withoutShown,
	withStack,
} from "./model";

const link = (cell: string, params: Params = {}): Link => ({ cell, params });
const trays = (...cells: string[]): TrayState =>
	cells.reduce((s, cell) => addTray(s, link(cell)), NO_TRAYS);
const side = (s: TrayState, id: string): TrayState => ({ ...s, mode: "side", open: [], side: id });
const look = (name: string): Look => ({ name, icon: "", kind: "page", spec: "s" });
const read = (data: unknown) => parseTrays(JSON.stringify(data));

describe("opening a window", () => {
	it("adds it at the end of the bar, open and in front, with its params", () => {
		const s = addTray(trays("a"), link("b", { q: "1" }));
		expect(s).toMatchObject({ order: ["a", "b"], open: ["a", "b"], front: "b" });
		expect(s.params).toEqual({ a: {}, b: { q: "1" } });
	});

	it("holds five, and lets a minimized one go before an open one", () => {
		const s = addTray({ ...trays("a", "b", "c", "d", "e"), open: ["a", "c", "e"] }, link("f"));
		expect(s.order).toEqual(["a", "c", "d", "e", "f"]);
		expect(Object.keys(s.params).sort()).toEqual(["a", "c", "d", "e", "f"]);
	});

	it("opens the one window of a cell that it holds, with the new params", () => {
		const s = addTray({ ...trays("a", "b"), open: ["b"] }, link("a", { q: "2" }));
		expect(s).toMatchObject({ order: ["a", "b"], open: ["b", "a"], front: "a" });
		expect(s.params.a).toEqual({ q: "2" });
		expect(addTray(s, link("a", { q: "2" }))).toBe(s);
	});
});

describe("taking one out", () => {
	it("drops its params and its look", () => {
		const s = removeTray(withLook(trays("a", "b"), "b", look("B")), "b");
		expect(s).toMatchObject({ order: ["a"], params: { a: {} }, looks: {} });
		expect(removeTray(s, "x")).toBe(s);
	});

	it("does so with what the stage shows", () => {
		const s = trays("a", "b", "c");
		expect(withoutShown(s, ["b", "x"]).order).toEqual(["a", "c"]);
		expect(withoutShown(side(s, "a"), ["a"]).side).toBeNull();
		expect(withoutShown(s, ["x"])).toBe(s);
	});
});

describe("a change of softstone's stack", () => {
	const s = trays("a", "b");

	it("is taken, the params kept, those of a closed one dropped", () => {
		const next = withStack(s, {
			...s,
			mode: "free",
			positions: { a: { x: 10, y: 20, corner: "top-left" } },
			sizes: { a: { width: 400, height: 300 } },
		});
		expect(next.mode).toBe("free");
		expect(next.positions.a).toEqual({ x: 10, y: 20, corner: "top-left" });
		expect(next.params).toBe(s.params);
		expect(withStack(s, { ...s, order: ["a"], front: "a" }).params).toEqual({ a: {} });
		expect(withStack(s, { ...s, order: ["a", "b", "x"], front: "x" }).order).toEqual(["a", "b"]);
		expect(withStack(s, { ...s })).toBe(s);
	});

	it("leaves the ones alone that softstone was not given", () => {
		// `b` is on the stage of this window, so softstone knew only of `a`, and minimized it.
		const next = withStack(s, { ...withoutShown(s, ["b"]), open: [] }, ["b"]);
		expect(next).toMatchObject({ order: ["a", "b"], open: ["b"], params: { a: {}, b: {} } });
		const panel = withStack(side(s, "b"), withoutShown(side(s, "b"), ["b"]), ["b"]);
		expect(panel.side).toBe("b");
	});
});

describe("another cell in a window", () => {
	it("takes its spot, its window and its size", () => {
		const base = { ...trays("a", "b"), sizes: { a: { width: 300, height: 200 } } };
		const s = retarget(withLook(base, "a", look("A")), "a", link("z", { q: "1" }));
		expect(s).toMatchObject({ order: ["z", "b"], open: ["z", "b"] });
		expect(s.sizes).toEqual({ z: { width: 300, height: 200 } });
		expect(s.params).toEqual({ z: { q: "1" }, b: {} });
		expect(s.looks).toEqual({});
		expect(retarget(side(trays("a"), "a"), "a", link("z"))).toMatchObject({
			side: "z",
			front: "z",
		});
	});

	it("is only other params for its own, and nothing for one it can't show", () => {
		const s = trays("a", "b");
		expect(retarget(s, "a", link("a", { q: "2" }))).toMatchObject({
			order: ["a", "b"],
			params: { a: { q: "2" }, b: {} },
		});
		expect(retarget(s, "a", link("a"))).toBe(s);
		expect(retarget(s, "x", link("z"))).toBe(s);
		expect(retarget(s, "a", link("b"))).toBe(s);
	});
});

it("moves one along the bar", () => {
	const s = trays("a", "b", "c");
	expect(moveTray(s, "c", "a").order).toEqual(["c", "a", "b"]);
	expect(moveTray(s, "a", null).order).toEqual(["b", "c", "a"]);
	expect(moveTray(s, "a", "b")).toBe(s);
	expect(moveTray(s, "x", "a")).toBe(s);
});

it("keeps how a cell looks while it holds it", () => {
	const s = withLook(trays("a"), "a", look("A"));
	expect(s.looks).toEqual({ a: look("A") });
	expect(withLook(s, "a", look("A"))).toBe(s);
	expect(withLook(s, "x", look("X"))).toBe(s);
});

describe("what is stored", () => {
	it("comes back as it was", () => {
		const base = withLook(addTray(trays("a"), link("b", { q: "1" })), "b", look("B"));
		const s = withStack(base, {
			...base,
			mode: "free",
			open: ["b"],
			sizes: { a: { width: 500, height: 400 } },
			positions: { b: { corner: "bottom-right", x: 40, y: 60 } },
			sideWidth: 480,
			bottomHeight: 320,
		});
		expect(read(s)).toEqual(s);
		expect(read(side(base, "a"))).toEqual(side(base, "a"));
	});

	it("is an empty tray for nothing, and for junk", () => {
		for (const raw of [null, "{oops", "[1,2]", '"a"']) expect(parseTrays(raw)).toEqual(NO_TRAYS);
	});

	it("loses what is not sound, what is there twice, and what is too many", () => {
		const s = read({ order: ["a", 3, "", "a", "b", "c", "d", "e", "f"], front: "f" });
		expect(s).toMatchObject({ order: ["b", "c", "d", "e", "f"], front: "f" });
		const repaired = read({
			mode: "middle",
			order: ["a", "b"],
			open: ["a", "zz", 4],
			front: "zz",
			sizes: { a: { width: -1, height: 300 }, b: { width: 400, height: 300 }, x: {} },
			positions: { a: { x: 1, y: 2 }, b: { x: 5, y: 6, corner: "top-right" } },
			sideWidth: "wide",
			bottomHeight: -5,
			params: { a: { q: "1", n: 2 }, b: "nope", x: { q: "9" } },
			looks: { a: { name: "A" }, b: look("B") },
		});
		expect(repaired).toEqual({
			...NO_TRAYS,
			order: ["a", "b"],
			open: ["a"],
			front: "b",
			sizes: { b: { width: 400, height: 300 } },
			positions: { b: { x: 5, y: 6, corner: "top-right" } },
			params: { a: { q: "1" }, b: {} },
			looks: { b: look("B") },
		});
	});
});
