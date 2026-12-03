// The floats' decisions: opening past the cap, the open-in-main lock, moving
// out of main, which floats show a pane, the kit's changes, and reading a
// stored state back, sound or not.

import { describe, expect, it } from "vitest";
import type { Route } from "../core/router";
import type { Item } from "../desk/model";
import {
	addFloat,
	type FloatState,
	floatedPlanes,
	mainFloatMove,
	NO_FLOATS,
	openFloatPlanes,
	parseFloats,
	removeFloat,
	serializeFloats,
	shutShown,
	withoutMissing,
	withStack,
} from "./model";

const link = (plane: string, params: Record<string, string> = {}) => ({ plane, params });

function floats(...planes: string[]): FloatState {
	return planes.reduce((s, p) => addFloat(s, link(p)), NO_FLOATS);
}

describe("addFloat", () => {
	it("adds a plane and opens its window in front with its params", () => {
		const s = addFloat(NO_FLOATS, link("a", { q: "1" }));
		expect(s.order).toEqual(["a"]);
		expect(s.open).toEqual(["a"]);
		expect(s.front).toBe("a");
		expect(s.params).toEqual({ a: { q: "1" } });
	});

	it("opens a shut float again, in place in the bar", () => {
		const shut = shutShown(floats("a", "b"), ["a"]);
		const s = addFloat(shut, link("a"));
		expect(s.order).toEqual(["a", "b"]);
		expect(s.open).toEqual(["b", "a"]);
	});

	it("takes the panel in side", () => {
		const side = { ...floats("a"), mode: "side" as const, open: [], side: "a" };
		const s = addFloat(side, link("b"));
		expect(s.side).toBe("b");
		expect(s.open).toEqual([]);
	});

	it("evicts the leftmost float past the cap, params and all", () => {
		const s = addFloat(floats("a", "b", "c"), link("d"));
		expect(s.order).toEqual(["b", "c", "d"]);
		expect(s.front).toBe("d");
		expect(Object.keys(s.params).sort()).toEqual(["b", "c", "d"]);
	});

	it("brings a floated plane forward without a new tab, and takes the new params", () => {
		const s = addFloat(floats("a", "b"), link("a", { q: "2" }));
		expect(s.order).toEqual(["a", "b"]);
		expect(s.front).toBe("a");
		expect(s.params.a).toEqual({ q: "2" });
	});

	it("unfolds a minimized stack", () => {
		const min = { ...floats("a"), minimized: true };
		expect(addFloat(min, link("b")).minimized).toBe(false);
	});

	it("is the same state when the plane is already in front with the same params", () => {
		const s = floats("a");
		expect(addFloat(s, link("a"))).toBe(s);
	});
});

describe("removeFloat", () => {
	it("closes a float and drops its params", () => {
		const s = removeFloat(floats("a", "b"), "b");
		expect(s.order).toEqual(["a"]);
		expect(s.params).toEqual({ a: {} });
	});

	it("is the same state for a plane that does not float", () => {
		const s = floats("a");
		expect(removeFloat(s, "x")).toBe(s);
	});
});

describe("withStack", () => {
	it("takes the stack's changes and keeps the params", () => {
		const s = floats("a", "b");
		const next = withStack(s, {
			...s,
			mode: "free",
			positions: { a: { x: 10, y: 20 } },
			sizes: { a: { width: 400, height: 300 } },
		});
		expect(next.mode).toBe("free");
		expect(next.positions.a).toEqual({ x: 10, y: 20 });
		expect(next.sizes.a).toEqual({ width: 400, height: 300 });
		expect(next.params).toBe(s.params);
	});

	it("drops the params of a float the stack closed", () => {
		const s = floats("a", "b");
		const next = withStack(s, { ...s, order: ["a"], front: "a" });
		expect(next.params).toEqual({ a: {} });
	});

	it("never opens a float the store does not know", () => {
		const s = floats("a");
		expect(withStack(s, { ...s, order: ["a", "x"], front: "x" }).order).toEqual(["a"]);
	});

	it("is the same state when nothing changed", () => {
		const s = floats("a");
		expect(withStack(s, { ...s })).toBe(s);
	});
});

describe("floatedPlanes", () => {
	it("lists the floats in tab order with their params", () => {
		const s = addFloat(floats("a"), link("b", { t: "x" }));
		expect(floatedPlanes(s)).toEqual([
			{ plane: "a", params: {} },
			{ plane: "b", params: { t: "x" } },
		]);
	});
});

// -- The duplicate rule -------------------------------------------------------

const pane = (plane: string) => ({ share: 1, original: link(plane) });
const strip: Item = { id: "i1", kind: "strip", columns: [{ panes: [pane("a"), pane("b")] }] };
const planeItem: Item = { id: "i2", kind: "plane", original: link("a"), recent: link("c") };
const onItem = (item: Item): Route => ({ kind: "item", desk: "d1", name: "", item, focus: "a" });

describe("mainFloatMove", () => {
	it("floats a plane main does not show as it is", () => {
		expect(mainFloatMove({ kind: "pending" }, "a", "home")).toEqual({ kind: "float" });
		expect(mainFloatMove({ kind: "solo", plane: "x", params: {} }, "a", "home")).toEqual({
			kind: "float",
		});
		expect(mainFloatMove(onItem(strip), "z", "home")).toEqual({ kind: "float" });
		expect(mainFloatMove({ kind: "desk", desk: "d1", name: "" }, "a", "home")).toEqual({
			kind: "float",
		});
	});

	it("sends a solo plane's main home first", () => {
		expect(mainFloatMove({ kind: "solo", plane: "a", params: {} }, "a", "home")).toEqual({
			kind: "solo",
			home: "home",
		});
	});

	it("leaves the solo home plane where it is, and any solo plane before the roles land", () => {
		const solo = (plane: string): Route => ({ kind: "solo", plane, params: {} });
		expect(mainFloatMove(solo("home"), "home", "home")).toEqual({ kind: "stay" });
		expect(mainFloatMove(solo("a"), "a", "")).toEqual({ kind: "stay" });
	});

	it("takes a plane item's shown plane out of its desk, and floats its original as it is", () => {
		expect(mainFloatMove(onItem(planeItem), "c", "home")).toEqual({
			kind: "plane",
			desk: "d1",
			item: "i2",
		});
		expect(mainFloatMove(onItem(planeItem), "a", "home")).toEqual({ kind: "float" });
	});

	it("takes a strip's pane out of the strip", () => {
		expect(mainFloatMove(onItem(strip), "b", "home")).toEqual({
			kind: "strip",
			desk: "d1",
			item: "i1",
		});
	});
});

describe("shutShown", () => {
	it("shuts the floats main shows and keeps them in the bar", () => {
		const s = shutShown(floats("a", "b", "c"), ["b", "x"]);
		expect(s.order).toEqual(["a", "b", "c"]);
		expect(s.open).toEqual(["a", "c"]);
		expect(s.params).toHaveProperty("b");
	});

	it("shuts the side panel when main shows its plane", () => {
		const side = { ...floats("a"), mode: "side" as const, open: [], side: "a" };
		expect(shutShown(side, ["a"]).side).toBeNull();
	});

	it("is the same state when main shows none of them open", () => {
		const s = floats("a");
		expect(shutShown(s, ["x"])).toBe(s);
		const shut = shutShown(s, ["a"]);
		expect(shutShown(shut, ["a"])).toBe(shut);
	});
});

describe("openFloatPlanes", () => {
	it("is the open windows on a desktop, never a locked one", () => {
		const s = floats("a", "b", "c");
		expect(openFloatPlanes(s, new Set(), false)).toEqual(["a", "b", "c"]);
		expect(openFloatPlanes(s, new Set(["b"]), false)).toEqual(["a", "c"]);
		expect(openFloatPlanes(shutShown(s, ["a"]), new Set(), false)).toEqual(["b", "c"]);
	});

	it("is the panel's float in side", () => {
		const side = { ...floats("a", "b"), mode: "side" as const, open: [], side: "a" };
		expect(openFloatPlanes(side, new Set(), false)).toEqual(["a"]);
		expect(openFloatPlanes({ ...side, side: null }, new Set(), false)).toEqual([]);
	});

	it("is the sheet's front on the phone, minimized or not, past a locked one", () => {
		const s = floats("a", "b");
		expect(openFloatPlanes(s, new Set(), true)).toEqual(["b"]);
		expect(openFloatPlanes({ ...s, minimized: true }, new Set(), true)).toEqual(["b"]);
		expect(openFloatPlanes(s, new Set(["b"]), true)).toEqual(["a"]);
		expect(openFloatPlanes(s, new Set(["a", "b"]), true)).toEqual([]);
	});
});

describe("withoutMissing", () => {
	it("drops the floats of planes the space no longer has", () => {
		const s = withoutMissing(floats("a", "b"), (id) => id === "a");
		expect(s.order).toEqual(["a"]);
		expect(s.params).not.toHaveProperty("b");
	});

	it("is the same state when every plane is there", () => {
		const s = floats("a");
		expect(withoutMissing(s, () => true)).toBe(s);
	});
});

// -- Reading it back ----------------------------------------------------------

describe("parseFloats", () => {
	it("reads back what it wrote, mode and all", () => {
		const base = addFloat(floats("a"), link("b", { q: "1" }));
		const s = withStack(base, {
			...base,
			mode: "free",
			open: ["b"],
			sizes: { a: { width: 500, height: 400 } },
			positions: { b: { x: 40, y: 60 } },
			sideWidth: 480,
			minimized: true,
		});
		expect(parseFloats(serializeFloats(s))).toEqual(s);
	});

	it("reads back the side panel", () => {
		const s = withStack(floats("a", "b"), {
			...floats("a", "b"),
			mode: "side",
			open: [],
			side: "a",
		});
		expect(parseFloats(serializeFloats(s))).toEqual(s);
	});

	it("is no floats for nothing stored or junk", () => {
		expect(parseFloats(null)).toBe(NO_FLOATS);
		expect(parseFloats("{oops")).toBe(NO_FLOATS);
		expect(parseFloats("[1,2]")).toBe(NO_FLOATS);
		expect(parseFloats('"a"')).toBe(NO_FLOATS);
	});

	it("drops bad ids and duplicates, and holds the cap", () => {
		const raw = JSON.stringify({ order: ["a", 3, "", "a b", "a", "b", "c", "d"], front: "d" });
		const s = parseFloats(raw);
		expect(s.order).toEqual(["b", "c", "d"]);
		expect(s.front).toBe("d");
	});

	it("repairs a bad mode, front, open, sizes, places and params", () => {
		const raw = JSON.stringify({
			mode: "middle",
			order: ["a", "b"],
			open: ["a", "zz", 4],
			front: "zz",
			sizes: { a: { width: -1, height: 300 }, b: { width: 400, height: 300 }, x: {} },
			positions: { a: { x: "1", y: 2 }, b: { x: 5, y: 6 } },
			sideWidth: "wide",
			minimized: "yes",
			params: { a: { q: "1", n: 2 }, b: "nope", x: { q: "9" } },
		});
		const s = parseFloats(raw);
		expect(s.mode).toBe("bottom");
		expect(s.open).toEqual(["a"]);
		expect(s.front).toBe("b");
		expect(s.sizes).toEqual({ b: { width: 400, height: 300 } });
		expect(s.positions).toEqual({ b: { x: 5, y: 6 } });
		expect(s.sideWidth).toBeNull();
		expect(s.minimized).toBe(false);
		expect(s.params).toEqual({ a: { q: "1" }, b: {} });
	});

	it("reads an old stored state, corner and size, as bottom with nothing open", () => {
		const raw = JSON.stringify({ order: ["a"], front: "a", corner: "top-left", size: null });
		const s = parseFloats(raw);
		expect(s.mode).toBe("bottom");
		expect(s.order).toEqual(["a"]);
		expect(s.open).toEqual([]);
	});

	it("never reads an empty stack as minimized", () => {
		expect(parseFloats(JSON.stringify({ order: [], minimized: true })).minimized).toBe(false);
	});
});
