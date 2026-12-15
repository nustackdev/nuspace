// A cell's wait (./CellSkeleton.tsx) in jsdom: its lines hold their fire
// for the delay so a quick load never flashes them, the frame's box keeps
// its room meanwhile, and the view's wait taking over from the frame's
// shows at once.

import { SKELETON_DELAY_MS } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { CellSkeleton, type CellSkeletonProps } from "./CellSkeleton";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let host: HTMLDivElement;
let root: Root;

// One fake clock for the file, so it only goes forward: each test starts
// well clear of any skeleton an earlier one left, so none hands over.
beforeAll(() => {
	vi.useFakeTimers();
});

afterAll(() => {
	vi.useRealTimers();
});

beforeEach(() => {
	vi.advanceTimersByTime(10_000);
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
});

const render = (props: CellSkeletonProps | null) =>
	act(() => root.render(props ? <CellSkeleton {...props} /> : null));
const wait = (ms: number) => act(() => vi.advanceTimersByTime(ms));
const lines = () => host.querySelectorAll("[data-slot=skeleton]").length;

describe("the frame's wait", () => {
	it("keeps its box at once and shows its lines only after the delay", () => {
		render({ part: "frame", name: "intro" });
		expect(host.querySelector("[data-frame-loading]")).not.toBeNull();
		expect(lines()).toBe(0);
		expect(host.textContent).toBe("");
		wait(SKELETON_DELAY_MS);
		expect(lines()).toBe(2);
		expect(host.textContent).toBe("intro");
	});

	it("never shows on a quick load", () => {
		render({ part: "frame" });
		wait(SKELETON_DELAY_MS - 1);
		render(null);
		wait(SKELETON_DELAY_MS);
		expect(host.innerHTML).toBe("");
	});
});

describe("the view's wait", () => {
	it("draws nothing until its own delay, then its lines", () => {
		render({ part: "view" });
		expect(host.innerHTML).toBe("");
		wait(SKELETON_DELAY_MS - 1);
		expect(host.innerHTML).toBe("");
		wait(1);
		expect(host.querySelector("[data-view-loading]")).not.toBeNull();
		expect(lines()).toBe(2);
	});

	it("shows at once when it takes over from the frame's", () => {
		render({ part: "frame" });
		wait(SKELETON_DELAY_MS);
		expect(lines()).toBe(2);
		render({ part: "view" });
		expect(host.querySelector("[data-view-loading]")).not.toBeNull();
		expect(lines()).toBe(2);
	});
});
