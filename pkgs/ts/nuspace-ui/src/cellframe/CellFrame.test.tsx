// The CellFrame, rendered in jsdom: it registers its id in its slot's shown
// list (one debounced SpaceRef `shown`, sent again once watched), waits on
// its own skeleton holding the name it last had, draws the cell's UI off
// the slot's path, says its status with a glyph and its error in place, and
// drops its gutter when bare.

import type { TreeFrame } from "@nustackdev/ui-core";
import { flushOutbox, TooltipProvider, tree } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { heardWatches } from "../core/watched";
import { uiPath } from "../slot/address";
import { SPACE } from "../space/store";
import { mountSpace, spaceOp } from "../space/testing";
import { CellFrame, type Frame } from "./CellFrame";
import { SHOWN_DEBOUNCE_MS, shownIds } from "./shown";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const SHELL = ["shell"];
const SLOT = "p1";

let host: HTMLDivElement;
let root: Root;
let sent: TreeFrame[] = [];

const shownSent = () => {
	flushOutbox();
	return sent
		.map((f) => f.payload as Record<string, unknown>)
		.filter((p) => p.event === "shown")
		.map((p) => p.ids);
};

function draw(ids: string[], frame: Frame = "full") {
	act(() =>
		root.render(
			<TooltipProvider>
				{ids.map((id) => (
					<CellFrame key={id} shell={SHELL} slot={SLOT} plane="p1" id={id} frame={frame} editable />
				))}
			</TooltipProvider>,
		),
	);
}

function settle() {
	act(() => vi.advanceTimersByTime(SHOWN_DEBOUNCE_MS + 1));
}

function cell(id: string, extra: Record<string, unknown> = {}) {
	act(() =>
		spaceOp("set_nodes", {
			nodes: [{ id, kind: "cell", name: id, parent: "p1", source: "", draws: true, ...extra }],
		}),
	);
}

const frameOf = (id: string) => host.querySelector(`[data-cell="${id}"]`);

beforeEach(() => {
	vi.useFakeTimers();
	sent = [];
	tree.getState().setSender((f) => sent.push(f));
	tree.getState().setWatchAll(true);
	heardWatches();
	mountSpace();
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
});

afterEach(() => {
	act(() => root.unmount());
	settle();
	host.remove();
	tree.getState().setSender(null);
	tree.getState().setWatchAll(false);
	heardWatches();
	tree.getState().remove(SPACE);
	tree.getState().remove(SHELL);
	vi.useRealTimers();
});

describe("what a frame shows", () => {
	it("registers every shown id as one list, sent once per change", () => {
		draw(["a", "b", "c"]);
		expect(shownSent()).toEqual([]);
		settle();
		expect(shownSent()).toEqual([["a", "b", "c"]]);
		draw(["a", "c"]);
		settle();
		expect(shownSent().at(-1)).toEqual(["a", "c"]);
		expect(shownIds(SLOT)).toEqual(["a", "c"]);
		draw(["a", "c"]);
		settle();
		expect(shownSent()).toHaveLength(2);
	});

	it("sends its list again once the server starts watching `shown`", () => {
		tree.getState().setWatchAll(false);
		heardWatches();
		draw(["a"]);
		settle();
		expect(shownSent()).toEqual([]);
		act(() => {
			tree.getState().watch(SPACE, "shown");
			heardWatches();
		});
		expect(shownSent()).toEqual([["a"]]);
	});
});

describe("a frame's body", () => {
	it("waits on its own skeleton, holding the name it last had", () => {
		draw(["a"]);
		expect(frameOf("a")?.querySelector("[data-frame-loading]")).not.toBeNull();
		cell("a", { name: "intro" });
		expect(frameOf("a")?.querySelector("[data-frame-loading]")).toBeNull();
		act(() =>
			spaceOp("set_nodes", { nodes: [{ id: "a", kind: "cell", name: "intro", parent: "p1" }] }),
		);
		// A row sent without its source keeps the one held: no wait again.
		expect(frameOf("a")?.querySelector("[data-frame-loading]")).toBeNull();
	});

	it("draws the cell's UI off the slot's path", () => {
		cell("a");
		draw(["a"]);
		act(() => {
			tree.getState().write(
				[...uiPath(SHELL, SLOT, "a"), "out"].map((s, i, all) => [
					s,
					i === all.length - 1 ? "Text" : null,
				]),
				{ value: "hi" },
			);
		});
		expect(frameOf("a")?.querySelector("[data-cell-ui]")).not.toBeNull();
	});

	it("says no view for a cell that draws nothing", () => {
		cell("a", { draws: false });
		draw(["a"]);
		expect(frameOf("a")?.textContent).toContain("No view");
	});

	it("shows its status as a glyph, and its error in place", () => {
		cell("a");
		draw(["a"]);
		expect(frameOf("a")?.querySelector("[data-cell-status]")).toBeNull();
		act(() => spaceOp("set_status", { slot: SLOT, id: "a", state: "running" }));
		expect(
			frameOf("a")?.querySelector("[data-cell-status]")?.getAttribute("data-cell-status"),
		).toBe("running");
		act(() => spaceOp("set_status", { slot: SLOT, id: "a", state: "failed", error: "boom" }));
		expect(frameOf("a")?.textContent).toContain("boom");
		// Another slot's status is not this frame's.
		act(() => spaceOp("set_status", { slot: "p2", id: "a", state: "idle" }));
		expect(frameOf("a")?.textContent).toContain("boom");
	});

	it("draws its gutter when full, and none when bare", () => {
		cell("a");
		draw(["a"]);
		expect(frameOf("a")?.querySelector("[data-cell-grip]")).not.toBeNull();
		draw(["a"], "bare");
		expect(frameOf("a")?.getAttribute("data-frame")).toBe("bare");
		expect(frameOf("a")?.querySelector("[data-cell-grip]")).toBeNull();
	});
});
