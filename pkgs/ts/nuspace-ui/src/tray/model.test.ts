// The trays' decisions: opening past the cap, a plane the stage shows
// leaving the tray, a tray pointed at another plane in place, which trays
// show a pane, the kit's changes, and reading a stored state back, sound or
// not.

import { describe, expect, it } from "vitest";
import type { PlaneTree, TreeRow } from "../sidebar/types";
import {
	addTray,
	goneFromTree,
	NO_TRAYS,
	openTrayPlanes,
	parseTrays,
	removeTray,
	retarget,
	serializeTrays,
	TRAY_CAP,
	type TrayState,
	trayPlanes,
	withoutMissing,
	withoutShown,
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
		const shut = { ...trays("a", "b"), open: ["b"] };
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

	it("holds TRAY_CAP trays, five, without evicting", () => {
		expect(TRAY_CAP).toBe(5);
		const s = trays("a", "b", "c", "d", "e");
		expect(s.order).toEqual(["a", "b", "c", "d", "e"]);
		expect(s.front).toBe("e");
	});

	it("evicts the leftmost tray past the cap, params and all", () => {
		const s = addTray(trays("a", "b", "c", "d", "e"), link("f"));
		expect(s.order).toEqual(["b", "c", "d", "e", "f"]);
		expect(s.front).toBe("f");
		expect(Object.keys(s.params).sort()).toEqual(["b", "c", "d", "e", "f"]);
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

	it("never holds a plane twice: opening one in the tray opens its one tray", () => {
		const shut = { ...trays("a", "b"), open: ["b"] };
		const s = addTray(addTray(shut, link("a")), link("a"));
		expect(s.order).toEqual(["a", "b"]);
		expect(s.open).toEqual(["b", "a"]);
		expect(s.front).toBe("a");
		expect(Object.keys(s.params).sort()).toEqual(["a", "b"]);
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
});

// -- One place for a plane ------------------------------------------------------

describe("withoutShown", () => {
	it("drops the trays the stage shows, params and all", () => {
		const s = withoutShown(trays("a", "b", "c"), ["b", "x"]);
		expect(s.order).toEqual(["a", "c"]);
		expect(s.params).not.toHaveProperty("b");
	});

	it("frees the side panel when the stage shows its plane", () => {
		const side = { ...trays("a"), mode: "side" as const, open: [], side: "a" };
		expect(withoutShown(side, ["a"]).side).toBeNull();
	});

	it("is the same state when the stage shows none of them", () => {
		const s = trays("a");
		expect(withoutShown(s, ["x"])).toBe(s);
	});
});

describe("retarget", () => {
	it("points a tray at another plane in its place, its window and size kept", () => {
		const base = trays("a", "b");
		const s = retarget(
			{ ...base, sizes: { a: { width: 300, height: 200 } } },
			"a",
			link("z", { q: "1" }),
		);
		expect(s.order).toEqual(["z", "b"]);
		expect(s.open).toEqual(["z", "b"]);
		expect(s.sizes).toEqual({ z: { width: 300, height: 200 } });
		expect(s.params).toEqual({ z: { q: "1" }, b: {} });
	});

	it("takes the side panel and the front with it", () => {
		const side = { ...trays("a"), mode: "side" as const, open: [], side: "a", front: "a" };
		const s = retarget(side, "a", link("z"));
		expect(s.side).toBe("z");
		expect(s.front).toBe("z");
	});

	it("only changes the params for its own plane", () => {
		const s = retarget(trays("a"), "a", link("a", { q: "2" }));
		expect(s.order).toEqual(["a"]);
		expect(s.params.a).toEqual({ q: "2" });
	});

	it("is the same state for a tray it does not hold, or a plane the tray holds", () => {
		const s = trays("a", "b");
		expect(retarget(s, "x", link("z"))).toBe(s);
		expect(retarget(s, "a", link("b"))).toBe(s);
		expect(retarget(s, "a", link("a"))).toBe(s);
	});
});

describe("openTrayPlanes", () => {
	it("is the open tray panes on a desktop", () => {
		const s = trays("a", "b", "c");
		expect(openTrayPlanes(s, false)).toEqual(["a", "b", "c"]);
		expect(openTrayPlanes({ ...s, open: ["b", "c"] }, false)).toEqual(["b", "c"]);
	});

	it("is the panel's tray in side", () => {
		const side = { ...trays("a", "b"), mode: "side" as const, open: [], side: "a" };
		expect(openTrayPlanes(side, false)).toEqual(["a"]);
		expect(openTrayPlanes({ ...side, side: null }, false)).toEqual([]);
	});

	it("is the sheet's front on the phone, minimized or not", () => {
		const s = trays("a", "b");
		expect(openTrayPlanes(s, true)).toEqual(["b"]);
		expect(openTrayPlanes({ ...s, minimized: true }, true)).toEqual(["b"]);
	});
});

describe("withoutMissing", () => {
	it("drops the trays of planes the space no longer has", () => {
		const s = withoutMissing(trays("a", "b"), (id) => id === "a");
		expect(s.order).toEqual(["a"]);
		expect(s.params).not.toHaveProperty("b");
	});

	it("is the same state when every plane is there", () => {
		const s = trays("a");
		expect(withoutMissing(s, () => true)).toBe(s);
	});
});

/** A tree of `rows`, each `[id, parent, children]`; the root parents itself. */
function treeOf(...rows: [string, string, string[]][]): PlaneTree {
	const out: PlaneTree = {};
	for (const [id, parent, children] of rows) {
		const row: TreeRow = {
			id,
			kind: id === parent ? "space" : "plane",
			title: id,
			name: id,
			hidden: false,
			parent,
			children,
			spec: "",
			icon: "",
			system: false,
		};
		out[id] = row;
	}
	return out;
}

describe("goneFromTree", () => {
	it("is not gone for a plane the tree holds, nor one never seen", () => {
		const tree = treeOf(["space", "space", ["a"]], ["a", "space", []]);
		expect(goneFromTree(tree, "a", "space")).toBe(false);
		expect(goneFromTree(tree, "b", undefined)).toBe(false);
	});

	it("is not gone for a child under a folded parent, or a parent out of the tree", () => {
		const folded = treeOf(["space", "space", ["a"]], ["a", "space", []]);
		expect(goneFromTree(folded, "b", "a")).toBe(false);
		const fresh = treeOf(["space", "space", []]);
		expect(goneFromTree(fresh, "c", "a")).toBe(false);
	});

	it("is gone when the branch it sat in still ships open without it", () => {
		const tree = treeOf(["space", "space", ["a"]], ["a", "space", ["c"]], ["c", "a", []]);
		expect(goneFromTree(tree, "b", "a")).toBe(true);
	});

	it("is gone for a top level plane root no longer lists, root being always open", () => {
		expect(goneFromTree(treeOf(["space", "space", []]), "a", "space")).toBe(true);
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
			positions: { b: { corner: "bottom-right", x: 40, y: 60 } },
			sideWidth: 480,
			bottomHeight: 320,
			minimized: true,
		});
		expect(parseTrays(serializeTrays(s))).toEqual(s);
	});

	it("loads a plane stored twice once, the first kept", () => {
		const raw = JSON.stringify({
			order: ["a", "b", "a"],
			open: ["a", "b"],
			front: "b",
			params: { a: { q: "1" }, b: {} },
		});
		const s = parseTrays(raw, 9);
		expect(s.order).toEqual(["a", "b"]);
		expect(s.open).toEqual(["a", "b"]);
		expect(s.params).toEqual({ a: { q: "1" }, b: {} });
	});

	it("loads an older second tray on a plane as that plane's, or drops it after the first", () => {
		const raw = JSON.stringify({
			order: ["a_x1", "a", "b_x1", "c_x1"],
			open: ["a_x1", "b_x1"],
			front: "b_x1",
			planes: { a_x1: "a", b_x1: "b", c_x1: "" },
			params: { a_x1: { q: "1" }, a: { q: "2" }, b_x1: { t: "3" } },
			sizes: { b_x1: { width: 400, height: 300 } },
		});
		const s = parseTrays(raw, 9);
		expect(s.order).toEqual(["a", "b"]);
		expect(s.open).toEqual(["a", "b"]);
		expect(s.front).toBe("b");
		expect(s.params).toEqual({ a: { q: "1" }, b: { t: "3" } });
		expect(s.sizes).toEqual({ b: { width: 400, height: 300 } });
		expect(serializeTrays(s)).not.toContain("planes");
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
		const raw = JSON.stringify({
			order: ["a", 3, "", "a b", "a", "b", "c", "d", "e", "f"],
			front: "f",
		});
		const s = parseTrays(raw);
		expect(s.order).toEqual(["b", "c", "d", "e", "f"]);
		expect(s.front).toBe("f");
	});

	it("loads a place stored before pinning as a top left on the stage, a pinned one as is", () => {
		const raw = JSON.stringify({
			mode: "free",
			order: ["a", "b"],
			open: ["a", "b"],
			positions: { a: { x: 100, y: 50 }, b: { corner: "top-right", x: 20, y: 30 } },
			offsets: { a: 40, b: "far" },
		});
		const s = parseTrays(raw);
		expect(s.positions).toEqual({ a: { x: 100, y: 50 }, b: { corner: "top-right", x: 20, y: 30 } });
		// Stored offsets (an earlier build's) are ignored; the strip takes the default height.
		expect("offsets" in s).toBe(false);
		expect(s.bottomHeight).toBeNull();
		const bad = parseTrays(
			JSON.stringify({ order: ["a"], positions: { a: { corner: "middle", x: 1, y: 2 } } }),
		);
		expect(bad.positions).toEqual({ a: { x: 1, y: 2 } });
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
			bottomHeight: -5,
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
		expect(s.bottomHeight).toBeNull();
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
