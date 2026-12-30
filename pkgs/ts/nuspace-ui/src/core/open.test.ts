// What a click on a link does, and where a Cell is brought from: on one Cell
// by itself, and on a desk, against the played server.

import { History } from "@nustackdev/ui-kit";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { openSpace, type Space } from "../testing/space";
import { knownDesks } from "./desks";
import { openInNewDesk, openRule, whereIs } from "./open";
import { currentRoute, focusedCell, resetRouter, setFound, showPath } from "./router";
import type { Desk, Item, Link } from "./wire";

const L = (cell: string, params: Record<string, string> = {}): Link => ({ cell, params });
const alone = (id: string, cell: string): Item => ({ id, kind: "cell", original: L(cell) });
const strip = (id: string, ...cells: string[]): Item => ({
	id,
	kind: "strip",
	columns: cells.map((cell) => ({ panes: [{ share: 1, original: L(cell) }] })),
});
const WORK: Desk = { name: "Work", items: [strip("s", "a", "b"), alone("c", "c")] };

const click = new MouseEvent("click");
/** A link, in the Viewer of `from` when given. */
const follow = (href: string, from = "", gesture: "plain" | "alt" = "plain") => {
	const viewer = document.createElement("section");
	if (from) viewer.setAttribute("data-viewer", from);
	const a = document.createElement("a");
	viewer.append(a);
	return openRule(href, gesture, a, click);
};
const url = () => History.current().url;
const items = (id: string) => knownDesks()?.[id]?.items;

let space: Space;
beforeEach(() => {
	window.history.replaceState(null, "", "/");
	resetRouter();
	space = openSpace({ desks: { work: WORK } });
});
afterEach(() => space.close());

describe("a link by itself", () => {
	it("is a move, but for one to what shows already", () => {
		History.push("/c/@m");
		showPath("m", ["m"]);
		const before = window.history.length;
		for (const href of ["/c/@m", "/c/m", "/"]) expect(follow(href)).toBe(true);
		expect(window.history.length).toBe(before);
		expect(follow("/c/@m?id=1")).toBe(true);
		expect(History.current().url).toBe("/c/@m?id=1");
		expect(follow("/c/notes")).toBe(true);
		expect(currentRoute()).toEqual({ kind: "pending" });
		expect(follow("/c/@m", "", "alt")).toBe(false);
	});

	it("shows its cell with its own params, and without any as it is on the desk", () => {
		History.push("/c/@m?id=1");
		follow("/c/@m");
		expect(url()).toBe("/c/@m");
		follow("/c/@m?id=2", "m");
		expect(url()).toBe("/c/@m?id=2");
		History.push("/d/work/s");
		follow("/c/@x?tab=1", "a");
		follow("/c/@x");
		expect(url()).toBe("/c/@x?tab=1");
	});
});

describe("a link in a pane of a desk", () => {
	beforeEach(() => void History.push("/d/work/s"));

	it("shows in its place, and the desk keeps the one it had", () => {
		expect(follow("/c/@x?tab=1", "b")).toBe(true);
		expect(url()).toBe("/d/work/s");
		expect(focusedCell()).toBe("x");
		expect(items("work")?.[0]).toMatchObject({
			columns: [
				{ panes: [{ original: L("a") }] },
				{ panes: [{ original: L("b"), recent: L("x", { tab: "1" }) }] },
			],
		});
		expect(space.heard.at(-1)).toMatchObject({
			event: "items.write",
			writes: [{ desk: "work", deletes: [], order: ["s", "c"] }],
		});
	});

	it("goes to its cell where that shows already, also on another item of the desk", () => {
		follow("/c/@a", "b");
		expect(focusedCell()).toBe("a");
		follow("/c/@c", "a");
		expect(url()).toBe("/d/work/c");
		expect(items("work")).toEqual(WORK.items);
	});

	it("waits for what a path names, and stays on the desk then", () => {
		follow("/c/growth", "a");
		expect(space.heard.at(-1)).toMatchObject({ event: "address.find", address: "/c/growth" });
		expect(currentRoute()).toMatchObject({ kind: "item", focus: "a" });
		setFound("/c/growth", "g");
		expect(url()).toBe("/d/work/s");
		expect(focusedCell()).toBe("g");
		follow("/c/nowhere", "a");
		setFound("/c/nowhere", "");
		expect(currentRoute()).toEqual({ kind: "missing", address: "/c/nowhere" });
	});

	it("opens by itself from outside of any, and the desk is there still", () => {
		follow("/c/@a");
		expect(currentRoute()).toEqual({ kind: "solo", cell: "a", params: {} });
		expect(items("work")).toEqual(WORK.items);
	});
});

it("opens in a new desk, and the one it is on keeps it", () => {
	History.push("/d/work/s");
	openInNewDesk(L("a"));
	const route = currentRoute();
	expect(route).toMatchObject({ kind: "item", focus: "a" });
	expect(route.kind === "item" && route.desk).not.toBe("work");
	expect(items("work")).toEqual(WORK.items);
	expect(whereIs("b")).toEqual({ kind: "none" });
	expect(space.heard.at(-1)).toMatchObject({ event: "desk.create", name: "Untitled" });
});
