// The CellFrame, rendered in jsdom: it shows its id in its slot (one
// debounced ShellRef `slot.shown` change per flush, every id again for a new
// session), waits on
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
import { holdShown, SPACE, spaceStatus } from "../space/store";
import { mountSpace, spaceOp } from "../space/testing";
import { CellFrame, type Frame } from "./CellFrame";
import { SHOWN_DEBOUNCE_MS } from "./shown";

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
		.filter((p) => p.event === "slot.shown")
		.map(({ slot, plane, show, hide }) => ({ slot, plane, show, hide }));
};

function draw(ids: string[], frame: Frame = "full") {
	act(() =>
		root.render(
			<TooltipProvider>
				{ids.map((id) => (
					<CellFrame key={id} shell={SHELL} slot={SLOT} plane="p1" id={id} frame={frame} />
				))}
			</TooltipProvider>,
		),
	);
}

function settle() {
	act(() => vi.advanceTimersByTime(SHOWN_DEBOUNCE_MS + 1));
}

/** Cell `id`'s row, as its frame's driver ships it once the frame showed it. */
function cell(id: string, extra: Record<string, unknown> = {}) {
	act(() => {
		holdShown(SLOT, id);
		spaceOp("set_nodes", {
			nodes: [{ id, kind: "cell", name: id, parent: "p1", source: "", draws: true, ...extra }],
		});
	});
}

const frameOf = (id: string) => host.querySelector(`[data-cell="${id}"]`);

beforeEach(() => {
	vi.useFakeTimers();
	sent = [];
	tree.setSender((f) => sent.push(f));
	tree.setWatchAll(true);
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
	tree.setSender(null);
	tree.setWatchAll(false);
	heardWatches();
	tree.remove(SPACE);
	tree.remove(SHELL);
	vi.useRealTimers();
});

describe("what a frame shows", () => {
	it("sends what it started and stopped showing, one change per flush", () => {
		draw(["a", "b", "c"]);
		expect(shownSent()).toEqual([]);
		settle();
		expect(shownSent()).toEqual([{ slot: SLOT, plane: "p1", show: ["a", "b", "c"], hide: [] }]);
		draw(["a", "c"]);
		settle();
		expect(shownSent().at(-1)).toEqual({ slot: SLOT, plane: "p1", show: [], hide: ["b"] });
		draw(["a", "c"]);
		settle();
		expect(shownSent()).toHaveLength(2);
	});

	it("sends nothing for an id shown and hidden inside one flush", () => {
		draw(["a"]);
		settle();
		draw(["a", "b"]);
		draw(["a"]);
		settle();
		expect(shownSent()).toHaveLength(1);
	});

	it("drops what it kept for a frame once its hide is sent", () => {
		draw(["a"]);
		settle();
		act(() => spaceOp("set_status", { slot: SLOT, id: "a", state: "running" }));
		expect(spaceStatus(SLOT, "a")).not.toBeNull();
		draw([]);
		settle();
		expect(spaceStatus(SLOT, "a")).toBeNull();
	});

	it("shows every mounted id again once a new session watches `slot.shown`", () => {
		tree.setWatchAll(false);
		heardWatches();
		draw(["a"]);
		settle();
		expect(shownSent()).toEqual([]);
		act(() => {
			tree.watch(SHELL, "slot.shown");
			heardWatches();
		});
		expect(shownSent()).toEqual([{ slot: SLOT, plane: "p1", show: ["a"], hide: [] }]);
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
			tree.write(
				[...uiPath(SHELL, SLOT, "", "a"), "out"].map((s, i, all) => [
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
