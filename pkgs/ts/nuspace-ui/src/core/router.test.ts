// The router in jsdom, on the kit's real History: what an address names, what
// waits for the server's answer, and how the address is spelled.

import { History } from "@nustackdev/ui-kit";
import { beforeEach, describe, expect, it } from "vitest";
import {
	currentRoute,
	focusedCell,
	paramsOf,
	pathHref,
	resetRouter,
	setFound,
	shapeOf,
	showPath,
} from "./router";

const at = (address: string) => window.history.replaceState(null, "", address);
const solo = (cell: string, params = {}) => ({ kind: "solo", cell, params });

beforeEach(() => {
	at("/");
	resetRouter();
});

describe("addresses", () => {
	it("tells a cell by its id, one by its path, home and nothing apart", () => {
		expect(shapeOf("/")).toEqual({ kind: "root", address: "/" });
		expect(shapeOf("/id/growth")).toEqual({ kind: "cell", cell: "growth" });
		// Only a path.
		expect(shapeOf("/c/@growth")).toEqual({ kind: "path", address: "/c/%40growth" });
		expect(shapeOf("/c/Work/my%20notes")).toEqual({ kind: "path", address: "/c/Work/my%20notes" });
		// Spelled one way, whatever way it came.
		expect(shapeOf("/c/Work/my notes/")).toEqual({ kind: "path", address: "/c/Work/my%20notes" });
		// The Cell above all others.
		expect(shapeOf("/c/")).toEqual({ kind: "path", address: "/c/" });
		for (const none of [
			"/growth",
			"/id",
			"/id/a/b",
			"/d",
			"/d/work/a/b",
			"/p/growth",
			"/c/%E0%A4%A",
		])
			expect(shapeOf(none)).toEqual({ kind: "none" });
	});

	it("builds the one of a path", () => {
		expect(pathHref(["Work", "a/b", "c?"])).toBe("/c/Work/a%2Fb/c%3F");
		expect(pathHref([])).toBe("/c/");
	});
});

describe("the route", () => {
	it("shows a cell by its id at once, with its query", () => {
		at("/id/m?id=1");
		expect(currentRoute()).toEqual(solo("m", { id: "1" }));
		expect(currentRoute()).toBe(currentRoute());
		expect(focusedCell()).toBe("m");
		expect(paramsOf("m")).toEqual({ id: "1" });
		expect(paramsOf("other")).toEqual({});
	});

	it("waits for the answer to a path, each time it is opened", () => {
		History.push("/c/growth?team=a");
		expect(currentRoute()).toEqual({ kind: "pending" });
		setFound("/c/growth", "g");
		expect(currentRoute()).toEqual(solo("g", { team: "a" }));
		History.push("/c/growth?team=b");
		expect(currentRoute()).toEqual(solo("g", { team: "b" }));
		History.push("/c/nope");
		expect(currentRoute()).toEqual({ kind: "pending" });
		// Too late: the window has gone on.
		setFound("/c/growth", "g");
		expect(currentRoute()).toEqual({ kind: "pending" });
		setFound("/c/nope", "");
		expect(currentRoute()).toEqual({ kind: "missing", address: "/c/nope" });
		History.push("/c/growth");
		expect(currentRoute()).toEqual({ kind: "pending" });
		History.push("/nope");
		expect(currentRoute()).toEqual({ kind: "missing", address: "/nope" });
	});

	it("asks at / each time, also after another cell was open", () => {
		expect(currentRoute()).toEqual({ kind: "pending" });
		setFound("/", "g");
		expect(currentRoute()).toEqual(solo("g"));
		showPath("g", ["growth"]);
		expect(History.current().url).toBe("/c/growth");
		History.push("/id/m?id=1");
		showPath("m", ["m"]);
		History.push("/");
		expect(currentRoute()).toEqual({ kind: "pending" });
	});
});

describe("the address", () => {
	it("is spelled by the path of what shows, the rest kept, and follows a rename", () => {
		History.push("/id/m?id=1#top");
		const before = window.history.length;
		const route = currentRoute();
		showPath("m", ["Work", "Notes"]);
		expect(History.current().url).toBe("/c/Work/Notes?id=1#top");
		expect(currentRoute()).toBe(route);
		showPath("m", ["Work", "Ideas"]);
		expect(History.current().url).toBe("/c/Work/Ideas?id=1#top");
		expect(window.history.length).toBe(before);
		// The old one is asked for as any other.
		History.push("/c/Work/Notes");
		expect(currentRoute()).toEqual({ kind: "pending" });
	});

	it("stays for a cell that doesn't show", () => {
		at("/id/m");
		showPath("other", ["other"]);
		expect(History.current().url).toBe("/id/m");
	});
});
