// Moving a cell to another plane: the cell menu's "Move to plane" asks
// SpaceRef `targets` as it opens, a page at a time, loads until the first
// lands under its token, lists every other plane by title, and a pick sends
// one SpaceRef `transfer`. A short or empty page with a cursor is asked past
// at once; a full screen waits for "More planes". The cell's leaving is the
// prog's.

import { act } from "react";
import { describe, expect, it } from "vitest";
import { spaceOp } from "../../../space/testing";
import { cell, host, notify, press, render, selected, typeInto } from "../../base/plane.testing";
import { coercePage, coerceTargets, TARGETS_SCREEN, type Target, targetsFrom } from "./transfer";

const T = (id: string, title = id.toUpperCase(), icon = ""): Target => ({ id, title, icon });

describe("targetsFrom", () => {
	it("is every other target, in the order the pages came, untitled ones named so", () => {
		const all = [T("p1"), T("z", "Zed"), T("a", ""), T("b", "Beta")];
		expect(targetsFrom(all, "p1")).toEqual([T("z", "Zed"), T("a", "Untitled"), T("b", "Beta")]);
	});

	it("is nothing when the plane is the only target", () => {
		expect(targetsFrom([T("p1")], "p1")).toEqual([]);
	});
});

describe("the targets answer", () => {
	it("keeps the planes of a page and its cursor, dropping entries with no id", () => {
		const list = [{ id: "p2", title: "Two", icon: "lucide:book" }, { title: "none" }, "junk"];
		expect(coerceTargets(list)).toEqual([T("p2", "Two", "lucide:book")]);
		expect(coercePage({ items: list, cursor: "k9" })).toEqual({
			items: [T("p2", "Two", "lucide:book")],
			cursor: "k9",
		});
		expect(coercePage(null)).toEqual({ items: [], cursor: "" });
	});

	it("reads a malformed list as none", () => {
		expect(coerceTargets(null)).toEqual([]);
		expect(coerceTargets({ id: "p2" })).toEqual([]);
	});
});

/** The asks for targets sent so far. */
const asks = () => notify.mock.calls.filter(([op]) => op === "targets");

/** The server's answer to the last `targets` ask, under its token: one page, the last unless `cursor`. */
function answer(list: Target[], cursor = "") {
	const token = asks().at(-1)?.[1].token;
	act(() => spaceOp("answer", { token, value: { items: list, cursor } }));
}

/** What was sent, the menu's own info asks left out. */
const sent = () => notify.mock.calls.filter(([op]) => op !== "info");

const grip = (id: string) =>
	host.querySelector<HTMLElement>(`[data-cell="${id}"] [data-cell-grip]`) as HTMLElement;
const menuItem = (label: string) =>
	[...document.querySelectorAll<HTMLElement>('[role^="menuitem"]')].find(
		(i) => i.textContent?.trim() === label,
	);
const rows = () => [...document.querySelectorAll<HTMLElement>('[cmdk-item=""]')];
/** The rows' plane ids, in order: cmdk's value on each. */
const ids = () => rows().map((r) => r.getAttribute("data-value"));
const loading = () => document.querySelector('[role="status"][aria-label="Loading planes"]');
const MOVE = "Move to plane…";

function openPicker(id: string) {
	press(grip(id), "Enter");
	act(() => menuItem(MOVE)?.click());
}

describe("Move to plane", () => {
	it("asks as it opens, loads, lists the answer, and sends one transfer to the plane picked", () => {
		render([cell("c1"), cell("c2")]);
		openPicker("c2");
		// The picker asked for targets, with a token for the answer.
		expect(sent()).toEqual([["targets", { token: expect.any(String) }]]);
		expect(loading()).not.toBeNull();
		expect(rows()).toEqual([]);
		answer([T("p1", "Here"), T("p3", "Three"), T("p2", "Two")]);
		expect(loading()).toBeNull();
		expect(ids()).toEqual(["p3", "p2"]);
		expect(rows()[0].textContent).toContain("Three");
		act(() => rows()[1].click());
		expect(notify.mock.calls.at(-1)).toEqual(["transfer", { id: "c2", parent: "p1", to: "p2" }]);
		expect(rows()).toEqual([]);
	});

	it("asks afresh each time it opens, loading again until answered", () => {
		render([cell("c1")]);
		openPicker("c1");
		answer([T("p1"), T("p2")]);
		press(document.querySelector("[cmdk-input]") as HTMLElement, "Escape");
		openPicker("c1");
		expect(asks()).toHaveLength(2);
		expect(loading()).not.toBeNull();
		answer([T("p1"), T("p4", "Four")]);
		expect(ids()).toEqual(["p4"]);
	});

	it("filters by what is typed", () => {
		render([cell("c1")]);
		openPicker("c1");
		answer([T("p1"), T("p2", "Notes"), T("p3", "Jobs")]);
		typeInto(document.querySelector("[cmdk-input]") as HTMLInputElement, "job");
		expect(ids()).toEqual(["p3"]);
	});

	it("asks past a short page at once, and waits for More planes past a screenful", () => {
		render([cell("c1")]);
		openPicker("c1");
		answer([], "k1");
		expect(asks().at(-1)?.[1]).toEqual({ token: expect.any(String), before: "k1" });
		const full = Array.from({ length: TARGETS_SCREEN }, (_, i) => T(`q${i}`));
		answer(full, "k2");
		expect(asks()).toHaveLength(2);
		const more = rows().find((r) => r.textContent?.includes("More planes"));
		act(() => more?.click());
		expect(asks().at(-1)?.[1]).toEqual({ token: expect.any(String), before: "k2" });
		answer([T("p9", "Nine")]);
		expect(ids()).toContain("p9");
	});

	it("says so when there is nowhere to go", () => {
		render([cell("c1")]);
		openPicker("c1");
		answer([T("p1")]);
		expect(document.body.textContent).toContain("No other plane to move to");
	});

	it("dismissed, sends no transfer and leaves the cell selected", () => {
		render([cell("c1")]);
		openPicker("c1");
		answer([T("p1"), T("p2")]);
		press(document.querySelector("[cmdk-input]") as HTMLElement, "Escape");
		expect(rows()).toEqual([]);
		expect(sent().map(([op]) => op)).toEqual(["targets"]);
		expect(selected()).toEqual(["c1"]);
	});

	it("is not offered without the remove switch", () => {
		render([cell("c1")], { remove: false });
		press(grip("c1"), "Enter");
		expect(menuItem("Restart cell")).toBeDefined();
		expect(menuItem(MOVE)).toBeUndefined();
	});
});
