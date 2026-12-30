// Viewport's follow: `viewport.follow {mode: "bottom"}` pins the
// body to its end as it grows (the content or the viewport), the person
// scrolling up pauses it and coming back to the end resumes it, the browser
// clamping the top as content shrinks keeps it, and "none" lets go.

import { describe, expect, it } from "vitest";
import { VIEWPORT } from "../../core/wire";
import { usePageFollow } from "../ref";
import { useAnchor } from "./anchor";
import { box, command, grow, type Hooks, mount, PATH, userScroll } from "./viewport.testing";

const following: Hooks = (vp, content) => {
	useAnchor(vp, content, usePageFollow(PATH));
};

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
		userScroll(200, false);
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
});
