// Viewport's scroll, driven off the PlaneRef's node: a one shot
// `viewport.scroll_to` applies once per seq (a replay or a remount moving
// nothing), waits for the plane to be ready and for a cell not drawn yet,
// and goes through the `apply` a face hands in; `viewport.scrolled` goes
// out throttled and is kept for the `viewport.scroll` read.

import { act } from "react";
import { describe, expect, it, vi } from "vitest";
import { coerceScroll, type ScrollCommand } from "../base/ref";
import { VIEWPORT } from "../base/wire";
import { type ApplyScroll, applyScroll, SCROLL_THROTTLE_MS, scrollOf, useScroll } from "./scroll";
import {
	box,
	command,
	draw,
	events,
	fakeLayout,
	grow,
	mount,
	PATH,
	read,
	remount,
	userScroll,
} from "./viewport.testing";

const scrolling =
	(scroll = true, ready = true, apply?: ApplyScroll) =>
	(vp: Parameters<typeof useScroll>[1], content: Parameters<typeof useScroll>[2]) =>
		useScroll(PATH, vp, content, { scroll, ready, apply });

describe("a one shot viewport.scroll_to", () => {
	it("applies once per seq: the same command again moves nothing", () => {
		box.height = 500;
		mount(scrolling(), [VIEWPORT.scrollTo, { to: "bottom", seq: "s1" }]);
		expect(box.top).toBe(400);
		userScroll(50);
		command(VIEWPORT.scrollTo, { to: "bottom", seq: "s1" });
		expect(box.top).toBe(50);
		command(VIEWPORT.scrollTo, { to: "top", seq: "s2" });
		expect(box.top).toBe(0);
		userScroll(70);
		command(VIEWPORT.scrollTo, { to: "top", seq: "s3" });
		expect(box.top).toBe(0);
	});

	it("does not replay on a remount", () => {
		box.height = 500;
		mount(scrolling(), [VIEWPORT.scrollTo, { to: "bottom", seq: "s1" }]);
		expect(box.top).toBe(400);
		userScroll(10);
		remount(scrolling());
		expect(box.top).toBe(10);
	});

	it("waits for the plane to be ready", () => {
		box.height = 500;
		mount(scrolling(true, false), [VIEWPORT.scrollTo, { to: "bottom", seq: "s1" }]);
		expect(box.top).toBe(0);
		draw(scrolling(true, true));
		expect(box.top).toBe(400);
	});

	it("applies whatever the scroll switch says", () => {
		box.height = 500;
		mount(scrolling(false), [VIEWPORT.scrollTo, { to: "bottom", seq: "s1" }]);
		expect(box.top).toBe(400);
	});

	it("goes through the face's apply, tried again as the content grows until it lands", () => {
		box.height = 500;
		const seen: ScrollCommand[] = [];
		let lands = false;
		const apply: ApplyScroll = (_vp, cmd) => {
			seen.push(cmd);
			return lands;
		};
		mount(scrolling(true, true, apply), [VIEWPORT.scrollTo, { to: "cell", cell: "c9", seq: "s1" }]);
		expect(seen).toHaveLength(1);
		expect(seen[0]).toMatchObject({ to: "cell", cell: "c9" });
		lands = true;
		grow(600);
		expect(seen).toHaveLength(2);
		grow(700);
		expect(seen).toHaveLength(2);
		// Landed, it is marked applied: a remount does not try it again.
		remount(scrolling(true, true, apply));
		expect(seen).toHaveLength(2);
	});

	it("drops a malformed command", () => {
		expect(coerceScroll({ to: "middle", seq: "s" })).toBeNull();
		expect(coerceScroll({ to: "top" })).toBeNull();
		expect(coerceScroll({ to: "cell", seq: "s" })).toBeNull();
		expect(coerceScroll({ to: "cell", cell: "c1", seq: 3, smooth: true })).toEqual({
			to: "cell",
			cell: "c1",
			smooth: true,
			seq: "3",
		});
	});
});

describe("applyScroll", () => {
	it("scrolls the viewport to a cell, and waits for one not drawn yet", () => {
		const vp = document.createElement("div");
		fakeLayout(vp);
		box.height = 1000;
		const cmd = { to: "cell" as const, cell: "c2", smooth: false, seq: "s" };
		expect(applyScroll(vp, cmd)).toBe(false);
		const cell = document.createElement("div");
		cell.dataset.cell = "c2";
		vp.append(cell);
		cell.getBoundingClientRect = () => ({ top: 340 }) as DOMRect;
		vp.getBoundingClientRect = () => ({ top: 40 }) as DOMRect;
		expect(applyScroll(vp, cmd)).toBe(true);
		expect(box.top).toBe(300);
	});

	it("scrolls smoothly through scrollTo when asked", () => {
		const vp = document.createElement("div");
		fakeLayout(vp);
		box.height = 500;
		const to = vi.fn();
		vp.scrollTo = to as unknown as typeof vp.scrollTo;
		expect(applyScroll(vp, { to: "bottom", cell: "", smooth: true, seq: "s" })).toBe(true);
		expect(to).toHaveBeenCalledWith({ top: 500, behavior: "smooth" });
		expect(box.top).toBe(0);
	});

	it("reads where the viewport is", () => {
		const vp = document.createElement("div");
		fakeLayout(vp);
		box.height = 50;
		expect(scrollOf(vp)).toEqual({ top: 0, height: 100, max: 0 });
		box.height = 300;
		box.top = 120;
		expect(scrollOf(vp)).toEqual({ top: 120, height: 100, max: 200 });
	});
});

describe("viewport.scrolled and the viewport.scroll read", () => {
	it("sends where the body is, throttled, and keeps it for the read", () => {
		vi.useFakeTimers();
		box.height = 500;
		mount(scrolling());
		userScroll(10);
		userScroll(20);
		userScroll(30);
		expect(events()).toEqual([]);
		act(() => vi.advanceTimersByTime(SCROLL_THROTTLE_MS));
		expect(events()).toEqual([[VIEWPORT.scrolled, { top: 30, height: 100, max: 400 }]]);
		expect(read(VIEWPORT.scroll)).toEqual({ top: 30, height: 100, max: 400 });
	});

	it("sends nothing with the switch off", () => {
		vi.useFakeTimers();
		box.height = 500;
		mount(scrolling());
		draw(scrolling(false));
		userScroll(30);
		act(() => vi.advanceTimersByTime(SCROLL_THROTTLE_MS));
		expect(events()).toEqual([]);
	});

	it("names no first id, whatever is drawn", () => {
		vi.useFakeTimers();
		box.height = 500;
		mount(scrolling());
		userScroll(30);
		act(() => vi.advanceTimersByTime(SCROLL_THROTTLE_MS));
		expect(events()[0]?.[1]).not.toHaveProperty("first");
	});
});
