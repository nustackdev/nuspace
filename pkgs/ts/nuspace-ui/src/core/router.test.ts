// The router in jsdom, on the kit's real History: what an address names, what
// waits for the server's answer, how the address is spelled, and which links
// are a move.

import { History } from "@nustackdev/ui-kit";
import { beforeEach, describe, expect, it } from "vitest";
import {
	currentRoute,
	focusedCell,
	forgetLast,
	forgetNowhere,
	openRule,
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
		expect(shapeOf("/c/@growth")).toEqual({ kind: "cell", cell: "growth" });
		expect(shapeOf("/c/Work/my%20notes")).toEqual({ kind: "path", address: "/c/Work/my%20notes" });
		// Spelled one way, whatever way it came.
		expect(shapeOf("/c/Work/my notes/")).toEqual({ kind: "path", address: "/c/Work/my%20notes" });
		// The Cell above all others.
		expect(shapeOf("/c/")).toEqual({ kind: "path", address: "/c/" });
		for (const none of ["/growth", "/d", "/p/growth", "/c/%E0%A4%A"])
			expect(shapeOf(none)).toEqual({ kind: "none" });
	});

	it("builds the one of a path", () => {
		expect(pathHref(["Work", "a/b", "c?"])).toBe("/c/Work/a%2Fb/c%3F");
		expect(pathHref([])).toBe("/c/");
	});
});

describe("the route", () => {
	it("shows a cell by its id at once, with its query", () => {
		at("/c/@m?id=1");
		expect(currentRoute()).toEqual(solo("m", { id: "1" }));
		expect(currentRoute()).toBe(currentRoute());
		expect(focusedCell()).toBe("m");
		expect(paramsOf("m")).toEqual({ id: "1" });
		expect(paramsOf("other")).toEqual({});
	});

	it("waits for the answer to a path, and keeps it", () => {
		at("/c/growth?team=a");
		expect(currentRoute()).toEqual({ kind: "pending" });
		setFound("/c/growth", "g");
		expect(currentRoute()).toEqual(solo("g", { team: "a" }));
		at("/c/nope");
		setFound("/c/nope", "");
		expect(currentRoute()).toEqual({ kind: "missing", address: "/c/nope" });
		at("/c/growth");
		expect(currentRoute()).toEqual(solo("g"));
		// Taken out, it may come back.
		setFound("/c/growth", "");
		expect(currentRoute()).toEqual(solo("g"));
		setFound("/c/growth", "g2");
		expect(currentRoute()).toEqual(solo("g2"));
		at("/c/nope");
		forgetNowhere();
		expect(currentRoute()).toEqual({ kind: "pending" });
		at("/nope");
		expect(currentRoute()).toEqual({ kind: "missing", address: "/nope" });
	});

	it("comes back at / to what showed last, else asks each time", () => {
		expect(currentRoute()).toEqual({ kind: "pending" });
		setFound("/", "g");
		expect(currentRoute()).toEqual(solo("g"));
		History.push("/c/@m?id=1");
		History.push("/");
		expect(currentRoute()).toEqual({ kind: "pending" });
		History.push("/c/@m?id=1");
		showPath("m", ["m"]);
		// Too late: the window has gone on.
		setFound("/", "g");
		History.push("/");
		expect(currentRoute()).toEqual(solo("m", { id: "1" }));
		showPath("m", ["m"]);
		expect(History.current().url).toBe("/c/m?id=1");
		forgetLast("m");
		History.push("/");
		expect(currentRoute()).toEqual({ kind: "pending" });
	});
});

describe("the address", () => {
	it("is spelled by the path of what shows, the rest kept, and follows a rename", () => {
		History.push("/c/@m?id=1#top");
		const before = window.history.length;
		const route = currentRoute();
		showPath("m", ["Work", "Notes"]);
		expect(History.current().url).toBe("/c/Work/Notes?id=1#top");
		expect(currentRoute()).toBe(route);
		showPath("m", ["Work", "Ideas"]);
		expect(History.current().url).toBe("/c/Work/Ideas?id=1#top");
		expect(window.history.length).toBe(before);
		// Another one may have the old name by now.
		History.push("/c/Work/Notes");
		expect(currentRoute()).toEqual({ kind: "pending" });
	});

	it("stays for a cell that doesn't show", () => {
		at("/c/@m");
		showPath("other", ["other"]);
		expect(History.current().url).toBe("/c/@m");
	});
});

describe("a link", () => {
	const a = document.createElement("a");
	const click = new MouseEvent("click");
	const follow = (href: string) => openRule(href, "plain", a, click);

	it("is a move, but for one to what shows already", () => {
		at("/c/@m");
		showPath("m", ["m"]);
		const before = window.history.length;
		for (const href of ["/c/@m", "/c/m", "/"]) expect(follow(href)).toBe(true);
		expect(window.history.length).toBe(before);
		expect(follow("/c/@m?id=1")).toBe(true);
		expect(History.current().url).toBe("/c/@m?id=1");
		expect(follow("/c/notes")).toBe(true);
		expect(currentRoute()).toEqual({ kind: "pending" });
		expect(openRule("/c/@m", "alt", a, click)).toBe(false);
	});
});
