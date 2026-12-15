// Viewport's follow on a Layout: `viewport.follow {mode: "bottom"}` pins the
// body to its end as it grows (the content or the viewport), the person
// scrolling up pauses it and coming back to the end resumes it, the browser
// clamping the top as content shrinks keeps it, and "none" lets go.

import { describe, expect, it } from "vitest";
import { type Follow, usePlaneFollow } from "../base/ref";
import { VIEWPORT } from "../base/wire";
import { atEnd, useFollow } from "./follow";
import { box, command, fakeLayout, grow, mount, PATH, userScroll } from "./viewport.testing";

const following = (vp: Parameters<typeof useFollow>[0], content: Parameters<typeof useFollow>[1]) =>
	useFollow(vp, content, usePlaneFollow(PATH));

const fixed =
	(mode: Follow) =>
	(vp: Parameters<typeof useFollow>[0], content: Parameters<typeof useFollow>[1]) =>
		useFollow(vp, content, mode);

describe("follow", () => {
	it("pins the body to its end as it grows", () => {
		mount(following, [VIEWPORT.follow, { mode: "bottom" }]);
		grow(300);
		expect(box.top).toBe(200);
		grow(500);
		expect(box.top).toBe(400);
	});

	it("pauses when the person scrolls up, and resumes at the end", () => {
		mount(following, [VIEWPORT.follow, { mode: "bottom" }]);
		grow(300);
		userScroll(120);
		grow(500);
		expect(box.top).toBe(120);
		userScroll(400);
		grow(700);
		expect(box.top).toBe(600);
	});

	it("keeps following when the content shrinks and the browser clamps the top", () => {
		mount(following, [VIEWPORT.follow, { mode: "bottom" }]);
		grow(500);
		expect(box.top).toBe(400);
		box.height = 300;
		userScroll(200);
		grow(600);
		expect(box.top).toBe(500);
	});

	it("does nothing while none, and stops when turned off", () => {
		mount(following);
		grow(300);
		expect(box.top).toBe(0);
		command(VIEWPORT.follow, { mode: "bottom" });
		grow(400);
		expect(box.top).toBe(300);
		command(VIEWPORT.follow, { mode: "none" });
		grow(600);
		expect(box.top).toBe(300);
	});

	it("does nothing when its face says none, whatever the node says", () => {
		mount(fixed("none"), [VIEWPORT.follow, { mode: "bottom" }]);
		grow(300);
		expect(box.top).toBe(0);
	});
});

describe("atEnd", () => {
	it("reads the end within its slack", () => {
		const vp = document.createElement("div");
		fakeLayout(vp);
		box.height = 300;
		box.top = 200;
		expect(atEnd(vp)).toBe(true);
		box.top = 198;
		expect(atEnd(vp)).toBe(true);
		box.top = 197;
		expect(atEnd(vp)).toBe(false);
	});
});
