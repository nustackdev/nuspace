// A cell's wait (./CellSkeleton.tsx) in jsdom: its lines hold their fire
// for the delay so a quick load never flashes them.

import { SKELETON_DELAY_MS } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { CellSkeleton } from "./CellSkeleton";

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

const render = (on: boolean) => act(() => root.render(on ? <CellSkeleton /> : null));
const wait = (ms: number) => act(() => vi.advanceTimersByTime(ms));
const lines = () => host.querySelectorAll("[data-slot=skeleton]").length;

describe("the view's wait", () => {
	it("draws nothing until its delay, then its lines", () => {
		render(true);
		expect(host.innerHTML).toBe("");
		wait(SKELETON_DELAY_MS - 1);
		expect(host.innerHTML).toBe("");
		wait(1);
		expect(host.querySelector("[data-view-loading]")).not.toBeNull();
		expect(lines()).toBe(2);
	});

	it("never shows on a quick load", () => {
		render(true);
		wait(SKELETON_DELAY_MS - 1);
		render(false);
		wait(SKELETON_DELAY_MS);
		expect(host.innerHTML).toBe("");
	});
});
