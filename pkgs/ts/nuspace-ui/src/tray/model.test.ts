// The trays' decisions: opening past the cap, the open-on-stage lock, moving
// off the stage, which trays show a pane, the kit's changes, and reading a
// stored state back, sound or not.

import { describe, expect, it } from "vitest";
import type { Route } from "../core/router";
import type { Item } from "../desk/model";
import {
	addTray,
	addTrayAgain,
	mintTrayId,
	NO_TRAYS,
	openTrayPlanes,
	parseTrays,
	planeOfTray,
	removeTray,
	serializeTrays,
	shutShown,
	stageTrayMove,
	type TrayState,
	trayPlanes,
	withoutMissing,
	withStack,
} from "./model";

const link = (plane: string, params: Record<string, string> = {}) => ({ plane, params });

function trays(...planes: string[]): TrayState {
	return planes.reduce((s, p) => addTray(s, link(p)), NO_TRAYS);
}

describe("addTray", () => {
	it("adds a plane and opens its tray pane in front with its params", () => {
		const s = addTray(NO_TRAYS, link("a", { q: "1" }));
		expect(s.order).toEqual(["a"]);
		expect(s.open).toEqual(["a"]);
		expect(s.front).toBe("a");
		expect(s.params).toEqual({ a: { q: "1" } });
	});

	it("opens a shut tray again, in place in the bar", () => {
		const shut = shutShown(trays("a", "b"), ["a"]);
		const s = addTray(shut, link("a"));
		expect(s.order).toEqual(["a", "b"]);
		expect(s.open).toEqual(["b", "a"]);
	});

	it("takes the panel in side", () => {
		const side = { ...trays("a"), mode: "side" as const, open: [], side: "a" };
		const s = addTray(side, link("b"));
		expect(s.side).toBe("b");
		expect(s.open).toEqual([]);
	});

	it("evicts the leftmost tray past the cap, params and all", () => {
		const s = addTray(trays("a", "b", "c"), link("d"));
		expect(s.order).toEqual(["b", "c", "d"]);
		expect(s.front).toBe("d");
		expect(Object.keys(s.params).sort()).toEqual(["b", "c", "d"]);
	});

	it("brings a plane in the tray forward without a new tab, and takes the new params", () => {
		const s = addTray(trays("a", "b"), link("a", { q: "2" }));
		expect(s.order).toEqual(["a", "b"]);
		expect(s.front).toBe("a");
		expect(s.params.a).toEqual({ q: "2" });
	});

	it("unfolds a minimized stack", () => {
		const min = { ...trays("a"), minimized: true };
		expect(addTray(min, link("b")).minimized).toBe(false);
	});

	it("is the same state when the plane is already in front with the same params", () => {
		const s = trays("a");
		expect(addTray(s, link("a"))).toBe(s);
	});
});

describe("removeTray", () => {
	it("closes a tray and drops its params", () => {
		const s = removeTray(trays("a", "b"), "b");
		expect(s.order).toEqual(["a"]);
		expect(s.params).toEqual({ a: {} });
	});

	it("is the same state for a plane that does not tray", () => {
		const s = trays("a");
		expect(removeTray(s, "x")).toBe(s);
	});
});

describe("withStack", () => {
	it("takes the stack's changes and keeps the params", () => {
		const s = trays("a", "b");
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

	it("drops the params of a tray the stack closed", () => {
		const s = trays("a", "b");
		const next = withStack(s, { ...s, order: ["a"], front: "a" });
		expect(next.params).toEqual({ a: {} });
	});

	it("never opens a tray the store does not know", () => {
		const s = trays("a");
		expect(withStack(s, { ...s, order: ["a", "x"], front: "x" }).order).toEqual(["a"]);
	});

	it("is the same state when nothing changed", () => {
		const s = trays("a");
		expect(withStack(s, { ...s })).toBe(s);
	});
});

describe("trayPlanes", () => {
	it("lists the trays in tab order with their params", () => {
		const s = addTray(trays("a"), link("b", { t: "x" }));
		expect(trayPlanes(s)).toEqual([
			{ pane: "a", plane: "a", params: {} },
			{ pane: "b", plane: "b", params: { t: "x" } },
		]);
	});

	it("lists a plane opened again under its own tray id", () => {
		const s = addTrayAgain(trays("a"), link("a", { t: "2" }), "a_x1");
		expect(trayPlanes(s)).toEqual([
			{ pane: "a", plane: "a", params: {} },
			{ pane: "a_x1", plane: "a", params: { t: "2" } },
		]);
	});
});

// -- Opening a plane again -----------------------------------------------------

describe("addTrayAgain", () => {
	it("opens a second tray on a plane in the tray, in front, the first kept", () => {
		const s = addTrayAgain(trays("a"), link("a", { q: "1" }), "a_x1");
		expect(s.order).toEqual(["a", "a_x1"]);
		expect(s.front).toBe("a_x1");
		expect(s.planes).toEqual({ a_x1: "a" });
		expect(s.params).toEqual({ a: {}, a_x1: { q: "1" } });
		expect(planeOfTray(s, "a_x1")).toBe("a");
		expect(planeOfTray(s, "a")).toBe("a");
	});

	it("is a plain add under the plane's own id", () => {
		expect(addTrayAgain(NO_TRAYS, link("a"), "a")).toEqual(addTray(NO_TRAYS, link("a")));
	});

	it("is never locked by the stage showing its plane", () => {
		const s = shutShown(addTrayAgain(trays("a"), link("a"), "a_x1"), ["a"]);
		expect(s.open).toEqual(["a_x1"]);
		expect(openTrayPlanes(s, new Set(["a"]), false)).toEqual(["a_x1"]);
	});

	it("forgets the plane of a tray closed or evicted", () => {
		const s = addTrayAgain(trays("a"), link("a"), "a_x1");
		expect(removeTray(s, "a_x1").planes).toEqual({});
		const full = addTray(addTray(addTray(s, link("b")), link("c")), link("d"));
		expect(full.order).not.toContain("a_x1");
		expect(full.planes).toEqual({});
	});

	it("mints an id apart from the plane's and every tray's", () => {
		const s = addTrayAgain(trays("a"), link("a"), "a_0000");
		const rolls = [0, 0.5];
		const id = mintTrayId(s, "a", () => rolls.shift() ?? 0.5);
		expect(id).toMatch(/^a_[a-z0-9]{4}$/);
		expect(id).not.toBe("a_0000");
		expect(rolls).toEqual([]);
	});
});

// -- The duplicate rule -------------------------------------------------------

const pane = (plane: string) => ({ share: 1, original: link(plane) });
const strip: Item = { id: "i1", kind: "strip", columns: [{ panes: [pane("a"), pane("b")] }] };
const planeItem: Item = { id: "i2", kind: "plane", original: link("a"), recent: link("c") };
const onItem = (item: Item): Route => ({ kind: "item", desk: "d1", name: "", item, focus: "a" });

describe("stageTrayMove", () => {
	it("puts a plane the stage does not show in the tray as it is", () => {
		expect(stageTrayMove({ kind: "pending" }, "a", "home")).toEqual({ kind: "tray" });
		expect(stageTrayMove({ kind: "solo", plane: "x", params: {} }, "a", "home")).toEqual({
			kind: "tray",
		});
		expect(stageTrayMove(onItem(strip), "z", "home")).toEqual({ kind: "tray" });
		expect(stageTrayMove({ kind: "desk", desk: "d1", name: "" }, "a", "home")).toEqual({
			kind: "tray",
		});
	});

	it("sends a solo plane home first", () => {
		expect(stageTrayMove({ kind: "solo", plane: "a", params: {} }, "a", "home")).toEqual({
			kind: "solo",
			home: "home",
		});
	});

	it("leaves the solo home plane where it is, and any solo plane before the roles land", () => {
		const solo = (plane: string): Route => ({ kind: "solo", plane, params: {} });
		expect(stageTrayMove(solo("home"), "home", "home")).toEqual({ kind: "stay" });
		expect(stageTrayMove(solo("a"), "a", "")).toEqual({ kind: "stay" });
	});

	it("takes a plane item's shown plane out of its desk, and trays its original as it is", () => {
		expect(stageTrayMove(onItem(planeItem), "c", "home")).toEqual({
			kind: "plane",
			desk: "d1",
			item: "i2",
		});
		expect(stageTrayMove(onItem(planeItem), "a", "home")).toEqual({ kind: "tray" });
	});

	it("takes a strip's pane out of the strip", () => {
		expect(stageTrayMove(onItem(strip), "b", "home")).toEqual({
			kind: "strip",
			desk: "d1",
			item: "i1",
		});
	});
});

describe("shutShown", () => {
	it("shuts the trays the stage shows and keeps them in the bar", () => {
		const s = shutShown(trays("a", "b", "c"), ["b", "x"]);
		expect(s.order).toEqual(["a", "b", "c"]);
		expect(s.open).toEqual(["a", "c"]);
		expect(s.params).toHaveProperty("b");
	});

	it("shuts the side panel when the stage shows its plane", () => {
		const side = { ...trays("a"), mode: "side" as const, open: [], side: "a" };
		expect(shutShown(side, ["a"]).side).toBeNull();
	});

	it("is the same state when the stage shows none of them open", () => {
		const s = trays("a");
		expect(shutShown(s, ["x"])).toBe(s);
		const shut = shutShown(s, ["a"]);
		expect(shutShown(shut, ["a"])).toBe(shut);
	});
});

describe("openTrayPlanes", () => {
	it("is the open tray panes on a desktop, never a locked one", () => {
		const s = trays("a", "b", "c");
		expect(openTrayPlanes(s, new Set(), false)).toEqual(["a", "b", "c"]);
		expect(openTrayPlanes(s, new Set(["b"]), false)).toEqual(["a", "c"]);
		expect(openTrayPlanes(shutShown(s, ["a"]), new Set(), false)).toEqual(["b", "c"]);
	});

	it("is the panel's tray in side", () => {
		const side = { ...trays("a", "b"), mode: "side" as const, open: [], side: "a" };
		expect(openTrayPlanes(side, new Set(), false)).toEqual(["a"]);
		expect(openTrayPlanes({ ...side, side: null }, new Set(), false)).toEqual([]);
	});

	it("is the sheet's front on the phone, minimized or not, past a locked one", () => {
		const s = trays("a", "b");
		expect(openTrayPlanes(s, new Set(), true)).toEqual(["b"]);
		expect(openTrayPlanes({ ...s, minimized: true }, new Set(), true)).toEqual(["b"]);
		expect(openTrayPlanes(s, new Set(["b"]), true)).toEqual(["a"]);
		expect(openTrayPlanes(s, new Set(["a", "b"]), true)).toEqual([]);
	});
});

describe("withoutMissing", () => {
	it("drops the trays of planes the space no longer has", () => {
		const s = withoutMissing(trays("a", "b"), (id) => id === "a");
		expect(s.order).toEqual(["a"]);
		expect(s.params).not.toHaveProperty("b");
	});

	it("drops a plane's trays opened again too", () => {
		const s = withoutMissing(addTrayAgain(trays("a", "b"), link("b"), "b_x1"), (id) => id === "a");
		expect(s.order).toEqual(["a"]);
		expect(s.planes).toEqual({});
	});

	it("is the same state when every plane is there", () => {
		const s = trays("a");
		expect(withoutMissing(s, () => true)).toBe(s);
	});
});

// -- Reading it back ----------------------------------------------------------

describe("parseTrays", () => {
	it("reads back what it wrote, mode and all", () => {
		const base = addTray(trays("a"), link("b", { q: "1" }));
		const s = withStack(base, {
			...base,
			mode: "free",
			open: ["b"],
			sizes: { a: { width: 500, height: 400 } },
			positions: { b: { x: 40, y: 60 } },
			sideWidth: 480,
			minimized: true,
		});
		expect(parseTrays(serializeTrays(s))).toEqual(s);
	});

	it("reads back a plane opened again", () => {
		const s = addTrayAgain(trays("a"), link("a", { q: "2" }), "a_x1");
		expect(parseTrays(serializeTrays(s))).toEqual(s);
	});

	it("drops a tray opened again whose plane is bad or its own id", () => {
		const raw = JSON.stringify({
			order: ["a", "a_x1", "a_x2", "b"],
			planes: { a_x1: "a", a_x2: "", b: "b", zz: "a" },
		});
		const s = parseTrays(raw, 9);
		expect(s.order).toEqual(["a", "a_x1"]);
		expect(s.planes).toEqual({ a_x1: "a" });
	});

	it("reads back the side panel", () => {
		const s = withStack(trays("a", "b"), {
			...trays("a", "b"),
			mode: "side",
			open: [],
			side: "a",
		});
		expect(parseTrays(serializeTrays(s))).toEqual(s);
	});

	it("is no trays for nothing stored or junk", () => {
		expect(parseTrays(null)).toBe(NO_TRAYS);
		expect(parseTrays("{oops")).toBe(NO_TRAYS);
		expect(parseTrays("[1,2]")).toBe(NO_TRAYS);
		expect(parseTrays('"a"')).toBe(NO_TRAYS);
	});

	it("drops bad ids and duplicates, and holds the cap", () => {
		const raw = JSON.stringify({ order: ["a", 3, "", "a b", "a", "b", "c", "d"], front: "d" });
		const s = parseTrays(raw);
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
		const s = parseTrays(raw);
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
		const s = parseTrays(raw);
		expect(s.mode).toBe("bottom");
		expect(s.order).toEqual(["a"]);
		expect(s.open).toEqual([]);
	});

	it("never reads an empty stack as minimized", () => {
		expect(parseTrays(JSON.stringify({ order: [], minimized: true })).minimized).toBe(false);
	});
});
