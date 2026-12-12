// The explorer in a slot, rendered in jsdom: a plane without the `web` class
// picks it, it draws the plane's facts, prog and cells read-only, holds its
// facts while new ones are on their way, offers no restart, no rename and
// no icon change, and sends nothing on its own. A plane of class `web` keeps
// its PlaneRef, and its header takes the rename and the icon.

import type { TreeFrame } from "@nustackdev/ui-core";
import { flushOutbox, TooltipProvider, tree } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setDesks, setRoles } from "../core/router";
import { VIEWER_ROWS } from "../menu/PlaneMenuItems";
import { slotPath } from "../slot/address";
import { Slot } from "../slot/Slot";
import { applySlotOp } from "../slot/state";
import { type ViewerKind, viewerOf } from "../slot/viewer";
import { setSlotViewer } from "../slot/viewers";
import { SPACE } from "../space/store";
import { mountSpace, spaceOp } from "../space/testing";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
globalThis.ResizeObserver ??= class {
	observe() {}
	unobserve() {}
	disconnect() {}
} as unknown as typeof ResizeObserver;

// What the header's plane menu was handed: its restart row follows
// `restart`, Rename... and Change icon... follow `edit`, each only where
// the plane's viewer takes it (../menu/PlaneMenuItems.tsx `VIEWER_ROWS`).
const header = vi.hoisted(() => ({
	onRestart: undefined as unknown,
	edit: undefined as unknown,
	viewer: undefined as unknown,
}));
vi.mock("../slot/SlotHeader", () => ({
	SlotHeader: (props: { menu: { restart?: () => void; edit?: unknown; viewer?: unknown } }) => {
		header.onRestart = props.menu.restart;
		header.edit = props.menu.edit;
		header.viewer = props.menu.viewer;
		return null;
	},
}));

const SHELL = ["shell"];
const PLANE = "p1";
const PATH = slotPath(SHELL, PLANE);

let host: HTMLDivElement;
let root: Root;
let sent: TreeFrame[] = [];

function slotOp(op: string, payload: unknown) {
	act(() => {
		tree.getState().write(PATH.map((s) => [s, null]));
		const props = { ...(tree.getState().getIn(PATH)?.props ?? {}) };
		applySlotOp(props, op, payload);
		tree.getState().setProps(PATH, props);
	});
}

/** The plane's node as the slot driver feeds it: `web` or not. */
function plane(classes: string[]) {
	act(() =>
		spaceOp("set_nodes", {
			nodes: [{ id: PLANE, kind: "plane", name: "workers", title: "Workers", classes }],
		}),
	);
}

const CELLS = [
	{ id: "c1", name: "poll-feed", source: "nu.print(1)", classes: ["job"] },
	{ id: "c2", name: "tidy-up", source: "", classes: [] },
];

const INFO = {
	plane_id: PLANE,
	spec: "nuverse.workers",
	label: "Workers",
	prog: "core.mp(cells)",
	classes: ["batch"],
	children: 1,
	created_at: 1_700_000_000,
	modified_at: 1_700_000_100,
	run: { id: "" },
	cells: CELLS,
};

function draw() {
	act(() => {
		root.render(
			<TooltipProvider>
				<Slot shell={SHELL} at={{ kind: "solo" }} slot={PLANE} plane={PLANE} focused />
			</TooltipProvider>,
		);
	});
}

const explorer = () => host.querySelector('[data-viewer="explorer"]');

beforeEach(() => {
	setDesks({});
	setRoles({ home: "", settings: "", search: "" });
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
	sent = [];
	tree.getState().setSender((f) => sent.push(f));
	tree.getState().setWatchAll(true);
	mountSpace();
	header.onRestart = undefined;
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
	tree.getState().setSender(null);
	tree.getState().setWatchAll(false);
	tree.getState().remove(SHELL);
	tree.getState().remove(SPACE);
	setSlotViewer(PLANE, "");
	vi.restoreAllMocks();
});

describe("viewerOf", () => {
	it("picks by the plane's classes, an override first", () => {
		expect(viewerOf("", { classes: ["web"] })).toBe("plane");
		expect(viewerOf("", { classes: ["batch"] })).toBe("explorer");
		expect(viewerOf("", null)).toBe("explorer");
		expect(viewerOf("explorer", { classes: ["web"] })).toBe("explorer");
	});
});

describe("the explorer", () => {
	it("draws a plane that does not draw itself read-only: facts, prog and cells", () => {
		plane(["batch"]);
		slotOp("set_explorer", { info: INFO });
		draw();
		const el = explorer();
		expect(el).not.toBeNull();
		const text = el?.textContent ?? "";
		expect(el?.querySelector("h1")).toBeNull();
		for (const s of ["nuverse.workers", "Workers", "batch", "poll-feed", "tidy-up", "job"]) {
			expect(text).toContain(s);
		}
		expect(text).toContain("core.mp(cells)");
		expect(text).toContain("nu.print(1)");
		expect(el?.querySelector('[contenteditable="true"]')).toBeNull();
		expect(VIEWER_ROWS[header.viewer as ViewerKind]).not.toContain("edit");
		expect(el?.querySelectorAll("[data-cell]").length).toBe(2);
	});

	it("offers no restart and sends nothing on its own", () => {
		plane([]);
		slotOp("set_explorer", { info: INFO });
		draw();
		flushOutbox();
		expect(VIEWER_ROWS[header.viewer as ViewerKind]).not.toContain("run");
		expect(sent.filter((f) => f.op === "notify")).toEqual([]);
	});

	it("waits for its facts, then keeps them while new ones are on their way", () => {
		plane([]);
		draw();
		expect(explorer()?.querySelector('[aria-busy="true"]')).not.toBeNull();
		expect(explorer()?.textContent).toContain("No cells in this plane");
		slotOp("set_explorer", { info: { ...INFO, cells: [] } });
		expect(explorer()?.textContent).toContain("nuverse.workers");
		slotOp("set_explorer", { info: null });
		expect(explorer()?.textContent).toContain("nuverse.workers");
	});

	it("leaves a plane of class web to its PlaneRef, with its restart", () => {
		plane(["web"]);
		draw();
		expect(explorer()).toBeNull();
		expect(typeof header.onRestart).toBe("function");
		expect(header.edit).toMatchObject({ name: "Workers", icon: "" });
		expect(VIEWER_ROWS[header.viewer as ViewerKind]).toEqual(["edit", "run", "view"]);
	});

	it("flips to the PlaneRef when the plane takes the class, and back by the override", () => {
		plane([]);
		draw();
		expect(explorer()).not.toBeNull();
		plane(["web"]);
		expect(explorer()).toBeNull();
		act(() => setSlotViewer(PLANE, "explorer"));
		expect(explorer()).not.toBeNull();
	});
});
