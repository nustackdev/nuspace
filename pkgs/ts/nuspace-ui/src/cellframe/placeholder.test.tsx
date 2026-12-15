// The cell placeholder (../design/cellframe.ts `cellFrameUndrawn`): a frame
// that has drawn nothing yet holds 50px, and lets it go once anything draws.
// The class's own selector is read back off it and put in a stylesheet, so
// jsdom computes the hold for each state of a real frame, bare and full.

import { OPS } from "@nustackdev/ui-core";
import { type NodeEntry, register, TooltipProvider, tree } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { cellFrameUndrawn } from "../design";
import type { CellState } from "../plane/base/types";
import { holdShown } from "../space/store";
import { mountSpace, spaceOp } from "../space/testing";
import { CellFrame } from "./CellFrame";
import { VIEW_LOADER_DELAY_MS } from "./Program";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

/** The arbitrary variant's selector, as Tailwind writes it for the class. */
const VARIANT = /^\[&(.+)\]:min-h-\[50px\]$/.exec(cellFrameUndrawn)?.[1] ?? "";
/** Marks the frame element the class sits on, so the rule reads it alone. */
const HOLDER = "[data-undrawn-holder]";

let style: HTMLStyleElement;
let host: HTMLDivElement;
let root: Root;

beforeAll(() => {
	register("Probe", Probe);
	style = document.createElement("style");
	style.textContent = `${HOLDER}${VARIANT.replaceAll("_", " ")} { min-height: 50px; }`;
	document.head.append(style);
});

afterAll(() => style.remove());

beforeEach(() => {
	vi.useFakeTimers();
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
	vi.useRealTimers();
});

type Frame = "bare" | "full";
type Row = { land?: boolean; draws?: boolean | null; state?: CellState; error?: string };

/** Frame `c1` as `frame`, its row landed as `row` says (`land: false` keeps it on its way). */
function render(frame: Frame, row: Row = {}, editing = false) {
	const { land = true, draws = true, state = "running", error = "" } = row;
	act(() => {
		holdShown("p1", "c1");
		if (land)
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
					frame={frame}
					editing={editing}
					onSetEditing={() => {}}
				/>
			</TooltipProvider>,
		);
	});
}

/** The element the placeholder class sits on: the bare frame, or the full frame's body. */
function holder(frame: Frame): HTMLElement {
	const el = host.querySelector<HTMLElement>(
		frame === "bare" ? "[data-frame=bare]" : "[data-cell-body]",
	);
	if (!el) throw new Error(`no ${frame} frame`);
	el.setAttribute("data-undrawn-holder", "");
	return el;
}

const holds = (frame: Frame) => getComputedStyle(holder(frame)).minHeight === "50px";

/** What c1's prog draws: one short line. */
const Probe: NodeEntry = { component: () => <span>hi</span> };

/** Draw the probe in c1's view, as its prog would. */
const draw = () =>
	act(() => tree.write([["shell"], ["ui"], ["p1"], [""], ["c1"], ["out", "Probe"]]));

/** A node lands in c1's view with nothing to draw. */
const land = () =>
	act(() =>
		tree.dispatch({
			op: OPS.write,
			ref: ["shell", "ui", "p1", "", "c1", "out"],
			payload: { value: "" },
		}),
	);

const wait = (ms: number) => act(() => vi.advanceTimersByTime(ms));

describe("the placeholder class", () => {
	it("is a min height of 50px under a :has() variant, nothing else", () => {
		expect(VARIANT.startsWith(":has(")).toBe(true);
		expect(cellFrameUndrawn.split(" ")).toHaveLength(1);
	});

	it.each(["bare", "full"] as const)("sits on the %s frame's holder", (frame) => {
		render(frame);
		expect(holder(frame).className.split(" ")).toContain(cellFrameUndrawn);
	});

	it("sits on the body of a full frame, not its row", () => {
		render("full");
		const row = host.querySelector<HTMLElement>("[data-frame=full]");
		expect(row?.className.split(" ")).not.toContain(cellFrameUndrawn);
	});
});

describe.each(["bare", "full"] as const)("a %s frame", (frame) => {
	it("holds 50px while its node is on its way", () => {
		render(frame, { land: false });
		expect(host.querySelector("[data-frame-loading]")).not.toBeNull();
		expect(holds(frame)).toBe(true);
	});

	it("holds 50px while its view is on the way, before and after the skeleton", () => {
		render(frame);
		expect(holds(frame)).toBe(true);
		wait(VIEW_LOADER_DELAY_MS);
		expect(host.querySelector("[data-view-loading]")).not.toBeNull();
		expect(holds(frame)).toBe(true);
	});

	it("lets the hold go once its view draws", () => {
		render(frame);
		expect(holds(frame)).toBe(true);
		draw();
		expect(host.querySelector("[data-cell-ui]")?.textContent).toContain("hi");
		expect(holds(frame)).toBe(false);
	});

	it("holds 50px while its view's node draws nothing yet", () => {
		render(frame);
		land();
		expect(host.querySelector("[data-cell-ui]")).not.toBeNull();
		expect(holds(frame)).toBe(true);
	});

	it("holds nothing once dropped: a gone frame is on its way out", () => {
		render(frame);
		expect(holds(frame)).toBe(true);
		act(() => spaceOp("drop_nodes", { ids: ["c1"] }));
		expect(holds(frame)).toBe(false);
	});

	it("holds nothing for a cell that draws no view", () => {
		render(frame, { draws: false });
		expect(host.textContent).toContain("No view");
		expect(holds(frame)).toBe(false);
	});

	it("holds nothing for a cell that shows an error in place", () => {
		render(frame, { state: "failed", error: "boom" });
		expect(host.textContent).toContain("boom");
		expect(holds(frame)).toBe(false);
	});

	it("holds nothing while its source is open", () => {
		render(frame, {}, true);
		expect(host.querySelector("[data-cell-program]")?.childElementCount).toBeGreaterThan(0);
		expect(holds(frame)).toBe(false);
	});
});

describe("a frame drawn inside another cell's view", () => {
	it("never holds the outer frame: only its own direct parts count", () => {
		render("bare");
		draw();
		const outer = holder("bare");
		const ui = outer.querySelector<HTMLElement>("[data-cell-ui]");
		const inner = document.createElement("div");
		inner.innerHTML = '<div data-frame-loading=""></div>';
		ui?.append(inner);
		expect(getComputedStyle(outer).minHeight).not.toBe("50px");
		inner.remove();
	});
});
