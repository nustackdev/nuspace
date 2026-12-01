// The dock's logic: which button is lit for the screen.

import { describe, expect, it } from "vitest";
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
