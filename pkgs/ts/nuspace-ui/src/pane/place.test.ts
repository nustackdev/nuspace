// What a pane's plane menu does from where it sits: Close where its place has
// one, and the params its links carry.

import { beforeEach, describe, expect, it } from "vitest";
import { resetRouter, setRoles } from "../core/router";
import type { PaneAt } from "../desk/drag";
import { PLACE_ROWS } from "../menu/PlaneMenuItems";
import { closeOf, placeOf } from "./place";

const AT: Record<string, PaneAt> = {
	strip: { kind: "strip", desk: "d", item: "s" },
	item: { kind: "plane", desk: "d", item: "i" },
	solo: { kind: "solo" },
	tray: { kind: "tray" },
};

beforeEach(() => {
	resetRouter();
	setRoles({ home: "home", settings: "", search: "" });
});

describe("a pane's place", () => {
	it("is the menu's place for where the pane sits", () => {
		expect(Object.entries(AT).map(([, at]) => placeOf(at))).toEqual([
			"strip",
			"item",
			"solo",
			"tray",
		]);
	});

	it.each(Object.keys(AT))("%s has Close only where its place shows it", (name) => {
		const at = AT[name];
		expect(closeOf(at, "p1") !== undefined).toBe(PLACE_ROWS[placeOf(at)].close !== undefined);
	});

	it("has no Close for a solo plane", () => {
		expect(closeOf(AT.solo, "home")).toBeUndefined();
	});
});
