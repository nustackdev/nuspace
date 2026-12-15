// The CellFrame, rendered in jsdom: it draws the cell's UI off the slot's
// path at once, with no row at all, and asks for nothing at rest. Its menu,
// while open, holds the cell's node, its entry and its exec in the slot's
// run, and lets them go as it closes; its source editor holds the source
// while open, and a submit stays `set_prog`. Bare, it drops its gutter.

import type { TreeFrame } from "@nustackdev/ui-core";
import { flushOutbox, TooltipProvider, tree } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ensureNode } from "../core/lists";
import { heardWatches } from "../core/watched";
import { slotPath, uiPath } from "../slot/address";
import { cellKey, runKey, SPACE, WATCH_DEBOUNCE_MS, watches, watchesRow } from "../space/store";
import { mountSpace, seedNodes, seedRun, spaceOp } from "../space/testing";
import { CellFrame, type Frame } from "./CellFrame";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const SHELL = ["shell"];
const SLOT = "p1";
const RUN = "r1";

let host: HTMLDivElement;
let root: Root;
let sent: TreeFrame[] = [];

/** The `watch` events sent so far, as `[table, key, on]`. */
const watched = () => {
	flushOutbox();
	return sent
		.flatMap((f) =>
			f.op === "batch"
				? (f.payload as [unknown, Record<string, unknown>][]).map(([, p]) => p)
				: [f.payload as Record<string, unknown>],
		)
		.filter((p) => p?.event === "watch")
		.map(({ table, key, on }) => [table, key, on]);
};

function draw(
	ids: string[],
	{ frame = "full", editing = false }: { frame?: Frame; editing?: boolean } = {},
) {
	act(() =>
		root.render(
			<TooltipProvider>
				{ids.map((id) => (
					<CellFrame
						key={id}
						shell={SHELL}
						slot={SLOT}
						plane="p1"
						id={id}
						frame={frame}
						editing={editing}
						onSetEditing={() => {}}
					/>
				))}
			</TooltipProvider>,
		),
	);
}

function settle() {
	act(() => vi.advanceTimersByTime(WATCH_DEBOUNCE_MS + 1));
}

const frameOf = (id: string) => host.querySelector(`[data-cell="${id}"]`);

/** Open cell `id`'s menu from its grip, as a press that never becomes a drag. */
function openMenu(id: string) {
	const grip = frameOf(id)?.querySelector<HTMLElement>("[data-cell-grip]");
	act(() => {
		grip?.dispatchEvent(new PointerEvent("pointerdown", { bubbles: true, button: 0 }));
		grip?.dispatchEvent(new KeyboardEvent("keydown", { bubbles: true, key: "Enter" }));
	});
}

beforeEach(() => {
	vi.useFakeTimers();
	sent = [];
	tree.setSender((f) => sent.push(f));
	tree.setWatchAll(true);
	heardWatches();
	mountSpace();
	ensureNode(slotPath(SHELL, SLOT));
	tree.setProps(slotPath(SHELL, SLOT), { drawn: RUN });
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
	watches.reset();
	tree.remove(SPACE);
	tree.remove(SHELL);
	vi.useRealTimers();
});

describe("a frame at rest", () => {
	it("draws the cell's UI at once, with no row landed", () => {
		draw(["a"]);
		const out = [...uiPath(SHELL, SLOT, RUN, "a"), "out"];
		act(() => tree.write(out.map((s, i, all) => [s, i === all.length - 1 ? "Text" : null, {}])));
		expect(frameOf("a")?.querySelector("[data-cell-ui]")).not.toBeNull();
		expect(frameOf("a")?.querySelector("[data-view-loading]")).toBeNull();
	});

	it("asks for nothing: a hundred frames send no watch", () => {
		draw(Array.from({ length: 100 }, (_, i) => `c${i}`));
		const out = (id: string) => [...uiPath(SHELL, SLOT, RUN, id), "out"];
		act(() => {
			for (let i = 0; i < 100; i++)
				tree.write(out(`c${i}`).map((s, j, all) => [s, j === all.length - 1 ? "Text" : null, {}]));
		});
		settle();
		expect(watched()).toEqual([]);
	});

	it("drops its gutter when bare", () => {
		draw(["a"], { frame: "bare" });
		expect(frameOf("a")?.getAttribute("data-frame")).toBe("bare");
		expect(frameOf("a")?.querySelector("[data-cell-gutter]")).toBeNull();
	});
});

describe("the menu", () => {
	it("holds the exec while open, then the node and the entry its row names, and lets them go as it closes", () => {
		draw(["a"]);
		openMenu("a");
		expect(document.querySelector("[role=menu]")).not.toBeNull();
		// The run is the one key it builds; nothing else until the run row names it.
		expect(watchesRow("runs", runKey(RUN, "a"))).toBe(true);
		expect(watchesRow("nodes", "a")).toBe(false);
		const key = runKey(RUN, "a");
		const entry = cellKey("p1", "a");
		act(() =>
			spaceOp("set_rows", {
				table: "runs",
				rows: {
					[key]: {
						id: key,
						node: "a",
						entry,
						state: "running",
						error: "",
						started: null,
						ended: null,
					},
				},
			}),
		);
		expect(watchesRow("nodes", "a")).toBe(true);
		expect(watchesRow("entries", entry)).toBe(true);
		settle();
		expect(watched()).toEqual([
			["runs", key, true],
			["nodes", "a", true],
			["entries", entry, true],
		]);
		act(() => {
			document.dispatchEvent(new KeyboardEvent("keydown", { bubbles: true, key: "Escape" }));
		});
		expect(watchesRow("runs", key)).toBe(false);
		expect(watchesRow("nodes", "a")).toBe(false);
		expect(watchesRow("entries", entry)).toBe(false);
	});

	it("follows a rename and a run as they land", () => {
		draw(["a"]);
		openMenu("a");
		const menu = () => document.querySelector("[role=menu]")?.textContent ?? "";
		act(() => {
			seedNodes([{ id: "a", kind: "cell", name: "intro", parent: "p1" }]);
			seedRun(RUN, "a", "failed", "boom");
		});
		expect(menu()).toContain("Failed");
		act(() => seedRun(RUN, "a", "running"));
		expect(menu()).toContain("Running");
	});
});

describe("the source editor", () => {
	it("holds the source while open, and draws it once it lands", () => {
		draw(["a"], { editing: true });
		expect(watchesRow("sources", "a")).toBe(true);
		expect(frameOf("a")?.querySelector("[data-source-loading]")).not.toBeNull();
		act(() => seedNodes([{ id: "a", kind: "cell", name: "a", parent: "p1", source: "x = 1" }]));
		expect(frameOf("a")?.querySelector("[data-source-loading]")).toBeNull();
		expect(frameOf("a")?.textContent).toContain("x = 1");
		draw(["a"]);
		expect(watchesRow("sources", "a")).toBe(false);
	});
});
