// A full CellFrame's row and a program that draws nothing, rendered in
// jsdom: one quiet "No view" line with its gutter controls handed or not
// alike, and an error stands in for it. A cell that draws but whose view has
// not arrived waits quietly, then shows a skeleton; one that drew and
// cleared its view shows the chip. The gutters: the grip left, the add
// right, the menu icon alone where the plane hands no drag.

import { OPS } from "@nustackdev/ui-core";
import { SKELETON_DELAY_MS, TooltipProvider, tree } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import type { CellState } from "../plane/base/types";
import { holdShown } from "../space/store";
import { mountSpace, spaceOp } from "../space/testing";
import { CellFrame } from "./CellFrame";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let host: HTMLDivElement;
let root: Root;

/** `handed`: the plane hands its drag and add (an enabled arrangement that takes an insert). */
function render(
	handed: boolean,
	state: CellState = "idle",
	error = "",
	draws: boolean | null = false,
	selection: { selected?: boolean; multi?: boolean } = {},
	editing = false,
) {
	const noop = () => {};
	act(() => {
		// The frame shows it as it mounts: its row lands for a shown id.
		holdShown("p1", "c1");
		spaceOp("set_nodes", {
			nodes: [{ id: "c1", kind: "cell", name: "c1", parent: "p1", source: "", draws }],
		});
		spaceOp("set_status", { slot: "p1", id: "c1", state, error });
		root.render(
			<TooltipProvider>
				<CellFrame
					shell={["shell"]}
					slot="p1"
					plane="p1"
					id="c1"
					selected={selection.selected ?? false}
					selectedStrong={(selection.selected ?? false) && (selection.multi ?? false)}
					editing={editing}
					onSetEditing={noop}
					onDrag={handed ? noop : undefined}
					onPlus={handed ? noop : undefined}
					onTransfer={noop}
				/>
			</TooltipProvider>,
		);
	});
}

const body = () => host.querySelector("[data-cell-body]")?.textContent ?? "";
const loading = () => host.querySelector("[data-view-loading]") !== null;

beforeEach(() => {
	mountSpace();
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
	tree.remove(["space"]);
	tree.remove(["shell"]);
});

describe("a cell with no view", () => {
	it.each([true, false])("shows the chip, handed=%s", (handed) => {
		render(handed);
		expect(body()).toBe("No view");
	});

	it("keeps the gutter beside it", () => {
		render(true, "running");
		expect(body()).toBe("No view");
		expect(host.querySelector("[data-cell] > :not([data-cell-body])")).not.toBeNull();
	});

	it.each([true, false])("gives way to an error, handed=%s", (handed) => {
		render(handed, "failed", "boom");
		expect(body()).toContain("boom");
		expect(body()).not.toContain("No view");
	});
});

describe("the controls", () => {
	const labels = () =>
		[...host.querySelectorAll("[data-cell-gutter] button")].map((b) =>
			b.getAttribute("aria-label"),
		);

	it("puts the grip left of the cell and the add right of it", () => {
		render(true, "running");
		expect(labels()).toEqual(["Drag to reorder, click for options", "Add a line below"]);
		const [left, body, right] = host.querySelectorAll("[data-cell] > *");
		expect(left.hasAttribute("data-cell-gutter")).toBe(true);
		expect(left.className).toContain("col-[gutter-l]");
		expect(body.hasAttribute("data-cell-body")).toBe(true);
		expect(right.hasAttribute("data-cell-gutter")).toBe(true);
		expect(right.className).toContain("col-[gutter-r]");
		expect(right.querySelector("[data-cell-add]")?.getAttribute("aria-label")).toBe(
			"Add a line below",
		);
	});

	it("shows the menu icon, not the grip, with no drag, and no add", () => {
		render(false, "running");
		expect(labels()).toEqual(["Cell options"]);
		expect(host.querySelector("[data-cell-grip]")?.classList.contains("cursor-grab")).toBe(false);
		expect(host.querySelector("[data-cell-add]")).toBeNull();
	});

	it("marks the one selected cell, not a cell in a wider selection", () => {
		const marked = () => host.querySelector("[data-cell]")?.hasAttribute("data-selected");
		render(true, "idle", "", false, { selected: true });
		expect(marked()).toBe(true);
		render(true, "idle", "", false, { selected: true, multi: true });
		expect(marked()).toBe(false);
	});
});

describe("a cell whose view is on the way", () => {
	// One fake clock for these, so it only goes forward: each test starts
	// well clear of the skeleton the one before left, so none hands over.
	beforeAll(() => {
		vi.useFakeTimers();
	});
	beforeEach(() => {
		vi.advanceTimersByTime(10_000);
	});
	afterAll(() => {
		vi.useRealTimers();
	});

	const wait = (ms: number) => act(() => vi.advanceTimersByTime(ms));

	it.each([
		[true, true],
		[false, true],
		[true, null],
		[false, null],
	])("waits, then shows a skeleton, handed=%s draws=%s", (handed, hasUi) => {
		render(handed, "running", "", hasUi);
		expect(body()).toBe("");
		expect(loading()).toBe(false);
		wait(SKELETON_DELAY_MS - 1);
		expect(loading()).toBe(false);
		wait(1);
		expect(loading()).toBe(true);
		expect(body()).not.toContain("No view");
	});

	it("shows the chip at once when the program draws nothing", () => {
		render(true, "running", "", false);
		expect(body()).toBe("No view");
		expect(loading()).toBe(false);
	});

	it.each([true, false])("gives way to an error, handed=%s", (handed) => {
		render(handed, "running", "", true);
		wait(SKELETON_DELAY_MS);
		render(handed, "failed", "boom", true);
		expect(loading()).toBe(false);
		expect(body()).toContain("boom");
		expect(body()).not.toContain("No view");
	});

	it("shows the chip, not the skeleton, once a drawn view is cleared", () => {
		const out = ["shell", "ui", "p1", "", "c1", "out"];
		render(true, "running", "", true);
		act(() => tree.dispatch({ op: OPS.write, ref: out, payload: { value: "hi" } }));
		expect(body()).not.toContain("No view");
		act(() => tree.dispatch({ op: OPS.remove, ref: out, payload: null }));
		expect(body()).toBe("No view");
		wait(SKELETON_DELAY_MS);
		expect(loading()).toBe(false);
		expect(body()).toBe("No view");
	});

	it.each(["idle", "stopped"] as const)("keeps waiting on a %s run", (state) => {
		render(false, state, "", true);
		wait(SKELETON_DELAY_MS);
		expect(loading()).toBe(true);
		expect(body()).not.toContain("No view");
	});
});
