// The header's back: the page's own trail of entries, and whether it has one
// under where it stands.

import { describe, expect, it } from "vitest";
import { canGoBack, startTrail, stepTrail, type Trail } from "./back";

const at = (url: string, state: unknown = null) => ({ url, state, path: url, query: {}, hash: "" });
const push = (t: Trail, url: string, state?: unknown) =>
	stepTrail(t, { kind: "push", entry: at(url, state) });
const pop = (t: Trail, url: string, state?: unknown) =>
	stepTrail(t, { kind: "pop", entry: at(url, state) });

describe("the trail", () => {
	it("has no back on a fresh load, one after a push", () => {
		const t = startTrail(at("/p/a"));
		expect(canGoBack(t)).toBe(false);
		expect(canGoBack(push(t, "/p/b"))).toBe(true);
	});

	it("steps back and forward along what it saw", () => {
		let t = push(push(startTrail(at("/p/a")), "/p/b"), "/p/c");
		t = pop(t, "/p/b");
		expect(t.at).toBe(1);
		t = pop(t, "/p/a");
		expect(canGoBack(t)).toBe(false);
		t = pop(t, "/p/b");
		expect(t.at).toBe(1);
	});

	it("tells entries apart by their state, the sidebar's mark among them", () => {
		let t = push(startTrail(at("/p/a")), "/p/a", { nuSidebar: true });
		t = pop(t, "/p/a");
		expect(canGoBack(t)).toBe(false);
	});

	it("keeps where it stands on a replace, drops what was ahead on a push", () => {
		let t = push(push(startTrail(at("/p/a")), "/p/b"), "/p/c");
		t = pop(t, "/p/b");
		t = push(t, "/p/d");
		expect(t.stops.map((s) => s.url)).toEqual(["/p/a", "/p/b", "/p/d"]);
		t = stepTrail(t, { kind: "replace", entry: at("/p/e") });
		expect(t.stops.map((s) => s.url)).toEqual(["/p/a", "/p/b", "/p/e"]);
		expect(t.at).toBe(2);
	});

	it("starts over on a pop it cannot place", () => {
		const t = pop(push(startTrail(at("/p/a")), "/p/b"), "/p/z");
		expect(canGoBack(t)).toBe(false);
		expect(t.stops.map((s) => s.url)).toEqual(["/p/z"]);
	});
});
