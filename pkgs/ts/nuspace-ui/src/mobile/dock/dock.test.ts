// The dock's logic: which button is lit for the screen, and the history
// marks its modes ride on.

import { describe, expect, it } from "vitest";
import { markOf, withMark } from "../entry";
import { activeTab } from "./model";

const ROLES = { home: "home", search: "search", settings: "settings" };
const solo = (plane: string) => ({ kind: "solo" as const, plane, params: {} });

describe("activeTab", () => {
	it("lights the role whose plane is on screen", () => {
		expect(activeTab(solo("home"), ROLES, false)).toBe("home");
		expect(activeTab(solo("settings"), ROLES, false)).toBe("settings");
	});

	it("lights the sidebar while it is open, whatever is under it", () => {
		expect(activeTab(solo("home"), ROLES, true)).toBe("sidebar");
	});

	it("lights nothing on another plane, a desk, or before the roles land", () => {
		expect(activeTab(solo("notes"), ROLES, false)).toBeNull();
		expect(activeTab({ kind: "desk", desk: "abcd1234", name: "Work" }, ROLES, false)).toBeNull();
		expect(activeTab(solo("home"), null, false)).toBeNull();
	});
});

describe("history marks", () => {
	it("reads a mark, nothing off state that is not an object", () => {
		expect(markOf({ state: { k: 1 } }, "k")).toBe(1);
		expect(markOf({ state: null }, "k")).toBeUndefined();
		expect(markOf({ state: [1] }, "k")).toBeUndefined();
		expect(markOf({ state: "x" }, "k")).toBeUndefined();
	});

	it("sets and drops a mark, keeping the rest, null when nothing is left", () => {
		expect(withMark(null, "k", 1)).toEqual({ k: 1 });
		expect(withMark({ a: 1 }, "k", "p")).toEqual({ a: 1, k: "p" });
		expect(withMark({ a: 1, k: "p" }, "k", null)).toEqual({ a: 1 });
		expect(withMark({ k: "p" }, "k", null)).toBeNull();
	});
});
