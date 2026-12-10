// What a pane's plane menu can do from where it sits: the actions each place
// hands are the rows the menu's table gives it, no more.

import { beforeEach, describe, expect, it } from "vitest";
import { resetRouter, setRoles } from "../core/router";
import type { PaneAt } from "../desk/drag";
import { PLACE_ROWS } from "../menu/PlaneMenuItems";
import { closeOf, placeActions, placeOf } from "./place";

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

	it.each(Object.keys(AT))("%s hands only the rows its place shows", (name) => {
		const at = AT[name];
		const acts = placeActions(at, "p1");
		const rows = PLACE_ROWS[placeOf(at)];
		for (const row of ["open", "side", "tray", "close"] as const) {
			expect(acts[row] !== undefined, `${name} ${row}`).toBe(rows[row] !== undefined);
		}
	});

	it("has no Close and no move to the tray for the solo home plane", () => {
		expect(closeOf(AT.solo, "home")).toBeUndefined();
		expect(placeActions(AT.solo, "home").tray).toBeUndefined();
	});
});
