// Opening a plane: every destination row against every place the plane can
// be (not on screen, full, the current desk, the tray), the link rule (a
// plane on screen focused, a tray pane's links in its tray), and the side
// placement itself.

import { catchAnchors } from "@nustackdev/ui-kit";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import type { Desk, Link, Strip } from "../desk/model";
import { openToTheSide, placeToTheSide } from "../desk/open";
import { closeTrayPane, getTrays, trayPlane } from "../tray/store";
import {
	follow,
	openInFull,
	openInNewDesk,
	openInTray,
	openRule,
	replaceInTray,
	trayless,
	whereIs,
} from "./open";
import {
	currentRoute,
	currentRoutes,
	focusedRoute,
	focusPane,
	itemHref,
	knownDesks,
	resetRouter,
	setDesks,
	setRoles,
} from "./router";

const DESK = "desk0001";
const L = (plane: string, params: Record<string, string> = {}): Link => ({ plane, params });

function strip(id: string, ...planes: string[]): Strip {
	return {
		id,
		kind: "strip",
		columns: planes.map((p) => ({ panes: [{ share: 1, original: L(p) }] })),
	};
}

const usual = (): Desk => ({
	name: "Work",
	items: [{ id: "pitem1", kind: "plane", original: L("a") }, strip("strip1", "b", "c", "d")],
});

function at(path: string) {
	window.history.replaceState(null, "", path);
}

const desk = (id = DESK) => knownDesks()?.[id] as Desk;
const others = () => Object.keys(knownDesks() ?? {}).filter((id) => id !== DESK);
const url = () => window.location.pathname + window.location.search;

/** The four places a plane can be, set up for plane `p`: "b" in the strip, a tray holding "t". */
const PLACES = {
	none: () => at(itemHref(DESK, "strip1")),
	full: () => at("/c/@b?k=v"),
	desk: () => at(itemHref(DESK, "strip1")),
	tray: () => {
		at(itemHref(DESK, "strip1"));
		trayPlane(L("t", { k: "v" }));
	},
} as const;

beforeEach(() => {
	resetRouter();
	setRoles({ home: "p_home" });
	setDesks({ [DESK]: usual() });
	at("/");
});

afterEach(() => {
	for (const id of getTrays().order) closeTrayPane(id);
});

describe("where a plane is", () => {
	it("is full, in the current desk, in the tray, or nowhere", () => {
		PLACES.full();
		expect(whereIs("b")).toEqual({ kind: "full", params: { k: "v" } });
		PLACES.desk();
		expect(whereIs("c")).toMatchObject({ kind: "desk", desk: DESK });
		PLACES.tray();
		expect(whereIs("t")).toEqual({ kind: "tray", params: { k: "v" } });
		expect(whereIs("zz")).toEqual({ kind: "none" });
	});

	it("counts the current desk's other items, never a desk the tab is not on", () => {
		at(itemHref(DESK, "pitem1"));
		expect(whereIs("c")).toMatchObject({ kind: "desk", item: { id: "strip1" } });
		at("/c/@s");
		expect(whereIs("c")).toEqual({ kind: "none" });
	});
});

describe("Open in full", () => {
	it("not on screen: full", () => {
		PLACES.none();
		openInFull("zz");
		expect(currentRoute()).toEqual({ kind: "solo", plane: "zz", params: {} });
	});

	it("from a desk pane: full with its params, the desk keeping its pane", () => {
		const d = usual();
		(d.items[1] as Strip).columns[0].panes[0].recent = L("b", { k: "v" });
		setDesks({ [DESK]: d });
		at(itemHref(DESK, "strip1"));
		openInFull("b");
		expect(currentRoute()).toEqual({ kind: "solo", plane: "b", params: { k: "v" } });
		expect(desk()).toBe(d);
	});

	it("from the tray: its window closes, full with the tray's params", () => {
		PLACES.tray();
		openInFull("t");
		expect(getTrays().order).toEqual([]);
		expect(currentRoute()).toEqual({ kind: "solo", plane: "t", params: { k: "v" } });
	});
});

describe("Open to the side", () => {
	it("not on screen: beside the focused pane of the current desk", () => {
		PLACES.none();
		focusPane(DESK, "strip1", "c");
		openToTheSide("zz");
		expect(currentRoutes()).toEqual(["b", "c", "zz", "d"]);
		expect(focusedRoute()).toBe("zz");
	});

	it("full: stays, no desk made", () => {
		PLACES.full();
		openToTheSide("b");
		expect(others()).toEqual([]);
		expect(url()).toBe("/c/@b?k=v");
	});

	it("in the current desk: focuses its pane, nothing written", () => {
		PLACES.desk();
		focusPane(DESK, "strip1", "d");
		const before = desk();
		openToTheSide("b");
		expect(desk()).toBe(before);
		expect(focusedRoute()).toBe("b");
	});

	it("in another item of the current desk: goes there, nothing written", () => {
		at(itemHref(DESK, "pitem1"));
		const before = desk();
		openToTheSide("c");
		expect(desk()).toBe(before);
		expect(currentRoute()).toMatchObject({ kind: "item", item: { id: "strip1" } });
		expect(focusedRoute()).toBe("c");
	});

	it("from the tray: its window closes, beside with the tray's params", () => {
		PLACES.tray();
		focusPane(DESK, "strip1", "d");
		openToTheSide("t");
		expect(getTrays().order).toEqual([]);
		expect(currentRoutes()).toEqual(["b", "c", "d", "t"]);
		const panes = (desk().items[1] as Strip).columns.flatMap((c) => c.panes);
		expect(panes.at(-1)?.original).toEqual(L("t", { k: "v" }));
	});
});

describe("Open in tray", () => {
	it("not on screen: into the tray, the stage as it was", () => {
		PLACES.none();
		openInTray("zz");
		expect(getTrays().order).toEqual(["zz"]);
		expect(currentRoutes()).toEqual(["b", "c", "d"]);
	});

	it("full: into the tray with its params, the stage gone home", () => {
		PLACES.full();
		openInTray("b");
		expect(getTrays().params.b).toEqual({ k: "v" });
		expect(currentRoute()).toMatchObject({ kind: "solo", plane: "p_home" });
	});

	it("in the current desk: the pane leaves the desk for the tray", () => {
		PLACES.desk();
		openInTray("c");
		expect(currentRoutes()).toEqual(["b", "d"]);
		expect(getTrays().order).toEqual(["c"]);
	});

	it("in another item of the current desk: that item leaves the desk", () => {
		at(itemHref(DESK, "strip1"));
		openInTray("a");
		expect(desk().items.map((i) => i.id)).toEqual(["strip1"]);
		expect(getTrays().order).toEqual(["a"]);
	});

	it("has nowhere to take home's own plane shown full", () => {
		at("/c/@p_home");
		expect(trayless("p_home")).toBe(true);
		openInTray("p_home");
		expect(getTrays().order).toEqual([]);
		expect(trayless("b")).toBe(false);
		at(itemHref(DESK, "strip1"));
		expect(trayless("p_home")).toBe(false);
	});
});

describe("a drop on a tray window (replace)", () => {
	/** The tray holding "w" (open, sized) and "t", as `PLACES.tray` sets it. */
	function windows() {
		PLACES.tray();
		trayPlane(L("w", { x: "1" }));
	}

	it("not on screen: the window shows it in place, its plane gone from the tray", () => {
		windows();
		const was = getTrays();
		replaceInTray("w", L("zz", { q: "2" }));
		expect(getTrays().order).toEqual(was.order.map((id) => (id === "w" ? "zz" : id)));
		expect(getTrays().open).toEqual(was.open.map((id) => (id === "w" ? "zz" : id)));
		expect(getTrays().params.zz).toEqual({ q: "2" });
		expect(getTrays().params.w).toBeUndefined();
		expect(currentRoutes()).toEqual(["b", "c", "d"]);
	});

	it("full: off the stage, with its params, the stage gone home", () => {
		at("/c/@b?k=v");
		trayPlane(L("w"));
		replaceInTray("w", L("b"));
		expect(getTrays().order).toEqual(["b"]);
		expect(getTrays().params.b).toEqual({ k: "v" });
		expect(currentRoute()).toMatchObject({ kind: "solo", plane: "p_home" });
	});

	it("in the current desk: the pane leaves the desk", () => {
		windows();
		replaceInTray("w", L("c"));
		expect(currentRoutes()).toEqual(["b", "d"]);
		expect(getTrays().order).toEqual(["t", "c"]);
	});

	it("in another window: that window closes, its params kept", () => {
		windows();
		replaceInTray("w", L("t"));
		expect(getTrays().order).toEqual(["t"]);
		expect(getTrays().params.t).toEqual({ k: "v" });
	});

	it("onto its own window: nothing moves", () => {
		windows();
		const was = getTrays();
		replaceInTray("w", L("w"));
		expect(getTrays().order).toEqual(was.order);
		expect(getTrays().params).toEqual(was.params);
	});

	it("leaves home's own plane shown full where it is", () => {
		at("/c/@p_home");
		trayPlane(L("w"));
		replaceInTray("w", L("p_home"));
		expect(getTrays().order).toEqual(["w"]);
	});
});

describe("Open in a new desk", () => {
	it("not on screen: a new desk of it, gone to", () => {
		PLACES.none();
		openInNewDesk("zz");
		const [id] = others();
		expect(desk(id).items).toMatchObject([{ kind: "plane", original: L("zz") }]);
		expect(currentRoute()).toMatchObject({ kind: "item", desk: id });
	});

	it("full: a copy with its params", () => {
		PLACES.full();
		openInNewDesk("b");
		const [id] = others();
		expect(desk(id).items).toMatchObject([{ original: L("b", { k: "v" }) }]);
	});

	it("in the current desk: a copy, the desk it is in kept", () => {
		PLACES.desk();
		openInNewDesk("c");
		expect(desk().items).toHaveLength(2);
		const [id] = others();
		expect(currentRoutes()).toEqual(["c"]);
		expect(currentRoute()).toMatchObject({ kind: "item", desk: id });
	});

	it("from the tray: its window closes, the desk with the tray's params", () => {
		PLACES.tray();
		openInNewDesk("t");
		expect(getTrays().order).toEqual([]);
		const [id] = others();
		expect(desk(id).items).toMatchObject([{ original: L("t", { k: "v" }) }]);
	});
});

describe("a link followed", () => {
	it("in a strip, to a plane another pane shows, focuses that pane as the desk model does", () => {
		at(itemHref(DESK, "strip1"));
		const before = desk();
		follow(L("c"), "b");
		expect(desk()).toBe(before);
		expect(focusedRoute()).toBe("c");
	});

	it("in a desk pane, to a plane another item shows, focuses it there, nothing written", () => {
		at(itemHref(DESK, "pitem1"));
		const before = desk();
		follow(L("c", { q: "1" }), "a");
		expect(desk()).toBe(before);
		expect(currentRoute()).toMatchObject({ kind: "item", item: { id: "strip1" } });
		expect(focusedRoute()).toBe("c");
	});

	it("in a desk pane, to a plane not on screen, writes the recent, the original kept", () => {
		at(itemHref(DESK, "pitem1"));
		follow(L("zz", { q: "1" }), "a");
		expect(desk().items[0]).toMatchObject({ original: L("a"), recent: L("zz", { q: "1" }) });
		expect(currentRoutes()).toEqual(["zz"]);
	});

	it("in full raises a plane the tray holds, and navigates full to one not on screen", () => {
		at("/c/@s");
		trayPlane(L("t"));
		trayPlane(L("u"));
		follow(L("t"), "s");
		expect(url()).toBe("/c/@s");
		expect(getTrays().front).toBe("t");
		follow(L("zz"), "s");
		expect(url()).toBe("/c/@zz");
	});

	it("in a tray pane raises another tray window holding it", () => {
		at(itemHref(DESK, "strip1"));
		trayPlane(L("t"));
		trayPlane(L("u"));
		follow(L("t"), "u", true);
		expect(getTrays().order).toEqual(["t", "u"]);
		expect(getTrays().front).toBe("t");
	});

	it("outside any pane opens full, its tray window closed, a desk holding it left as it is", () => {
		at(itemHref(DESK, "strip1"));
		const before = desk();
		follow(L("c"));
		expect(currentRoute()).toEqual({ kind: "solo", plane: "c", params: {} });
		expect(desk()).toBe(before);
		trayPlane(L("t", { k: "v" }));
		follow(L("t"));
		expect(getTrays().order).toEqual([]);
		expect(currentRoute()).toEqual({ kind: "solo", plane: "t", params: { k: "v" } });
	});

	it("in a tray pane, to a plane on the stage, focuses it there: it cannot show twice", () => {
		at(itemHref(DESK, "strip1"));
		trayPlane(L("t"));
		follow(L("c"), "t", true);
		expect(getTrays().order).toEqual(["t"]);
		expect(focusedRoute()).toBe("c");
	});

	it("in a tray pane points the tray at it, in place, the stage as it was", () => {
		at(itemHref(DESK, "strip1"));
		trayPlane(L("t"));
		trayPlane(L("u"));
		follow(L("zz", { q: "1" }), "t", true);
		expect(getTrays().order).toEqual(["zz", "u"]);
		expect(getTrays().params.zz).toEqual({ q: "1" });
		expect(currentRoutes()).toEqual(["b", "c", "d"]);
	});

	it("in a desk pane navigates it in place, outside any opens full", () => {
		at(itemHref(DESK, "strip1"));
		follow(L("zz"), "b");
		expect(currentRoutes()).toEqual(["zz", "c", "d"]);
		follow(L("yy"));
		expect(currentRoute()).toEqual({ kind: "solo", plane: "yy", params: {} });
	});

	it("to its own plane takes the new params in place", () => {
		at(itemHref(DESK, "strip1"));
		trayPlane(L("t"));
		follow(L("t", { q: "2" }), "t", true);
		expect(getTrays().params.t).toEqual({ q: "2" });
	});
});

describe("placing to the side", () => {
	it("makes a new desk of a full plane and the link, side by side, the link focused", () => {
		at("/c/@s?x=1");
		placeToTheSide(L("movie", { id: "1" }));
		const [id] = others();
		expect(desk(id).items).toHaveLength(1);
		expect(currentRoutes()).toEqual(["s", "movie"]);
		expect(focusedRoute()).toBe("movie");
		expect(currentRoute()).toMatchObject({ kind: "item", desk: id });
	});

	it("makes a plane item a strip, the link to its right", () => {
		at(itemHref(DESK, "pitem1"));
		openToTheSide("x");
		expect(desk().items[0]).toMatchObject({ id: "pitem1", kind: "strip" });
		expect(currentRoutes()).toEqual(["a", "x"]);
		expect(focusedRoute()).toBe("x");
	});

	it("puts the plane right of the focused pane", () => {
		at(itemHref(DESK, "strip1"));
		focusPane(DESK, "strip1", "c");
		openToTheSide("y");
		expect(currentRoutes()).toEqual(["b", "c", "y", "d"]);
		expect(focusedRoute()).toBe("y");
	});

	it("pins the link as an empty desk's first item", () => {
		setDesks({ [DESK]: usual(), desk0002: { name: "", items: [] } });
		at("/d/desk0002");
		openToTheSide("x");
		expect(desk("desk0002").items).toMatchObject([{ kind: "plane", original: L("x") }]);
		expect(currentRoutes()).toEqual(["x"]);
	});
});

describe("openRule", () => {
	let root: HTMLElement;
	let release: () => void;

	beforeEach(() => {
		root = document.createElement("div");
		document.body.append(root);
		release = catchAnchors(root, openRule);
		at(itemHref(DESK, "strip1"));
		focusPane(DESK, "strip1", "d");
	});

	afterEach(() => {
		release();
		root.remove();
	});

	function click(href: string, init: MouseEventInit, pane = "", tray = false) {
		const box = document.createElement("div");
		if (pane) box.setAttribute("data-pane", pane);
		const a = document.createElement("a");
		a.setAttribute("href", href);
		box.append(a);
		if (tray) {
			const slot = document.createElement("div");
			slot.setAttribute("data-slot", "tray");
			slot.append(box);
			root.append(slot);
		} else root.append(box);
		const e = new MouseEvent("click", { bubbles: true, cancelable: true, ...init });
		a.dispatchEvent(e);
		return e;
	}

	it("takes an Option Cmd click as a plain one: nothing opens to the side", () => {
		expect(click("/c/@x", { altKey: true, metaKey: true }, "b").defaultPrevented).toBe(true);
		expect(currentRoutes()).toEqual(["x", "c", "d"]);
	});

	it("navigates the pane a plain click sits in, a tray's in its tray", () => {
		click("/c/@x", {}, "b");
		expect(currentRoutes()).toEqual(["x", "c", "d"]);
		trayPlane(L("t"));
		click("/c/@y", {}, "t", true);
		expect(getTrays().order).toEqual(["y"]);
		expect(currentRoutes()).toEqual(["x", "c", "d"]);
	});

	it("leaves a desk or item url to the router, a Shift click to the browser", () => {
		click(itemHref(DESK, "pitem1"), {});
		click("/c/@y", { altKey: true, metaKey: true, shiftKey: true });
		expect(currentRoutes()).toEqual(["a"]);
		expect(others()).toEqual([]);
	});
});
