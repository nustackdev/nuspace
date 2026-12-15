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
import { applyListAt } from "../core/lists";
import { setDesks, setRoles } from "../core/router";
import { VIEWER_ROWS } from "../menu/PlaneMenuItems";
import { slotPath } from "../slot/address";
import { Slot } from "../slot/Slot";
import { applySlotOp, explorerPath } from "../slot/state";
import { type ViewerKind, viewerOf } from "../slot/viewer";
import { setSlotViewer } from "../slot/viewers";
import { SPACE, watches } from "../space/store";
import { mountSpace, seedNodes } from "../space/testing";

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
		tree.write(PATH.map((s) => [s, null]));
		const props = { ...(tree.getIn(PATH)?.props ?? {}) };
		applySlotOp(props, op, payload);
		tree.setProps(PATH, props);
	});
}

/** The plane's node as the slot driver feeds it: `web` or not. */
function plane(classes: string[]) {
	act(() => seedNodes([{ id: PLANE, kind: "plane", name: "Workers", classes }]));
}

const CELLS = [
	{
		id: "c1",
		kind: "cell",
		name: "poll-feed",
		parent: PLANE,
		source: "nu.print(1)",
		classes: ["job"],
	},
	{ id: "c2", kind: "cell", name: "tidy-up", parent: PLANE, source: "", classes: [] },
];

/** The explorer's cards by change, and each card's rows as the server feeds them once held. */
function cards(...ids: string[]) {
	act(() => {
		applyListAt(explorerPath(PATH), "insert", { ids, after: "" });
		seedNodes(CELLS.filter((c) => ids.includes(c.id)));
	});
}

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
	cells: 2,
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
	tree.setSender((f) => sent.push(f));
	tree.setWatchAll(true);
	mountSpace();
	header.onRestart = undefined;
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
	tree.setSender(null);
	tree.setWatchAll(false);
	tree.remove(SHELL);
	tree.remove(SPACE);
	watches.reset();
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
		slotOp("explorer.info", { info: INFO });
		draw();
		cards("c1", "c2");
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

	it("shows a more row while the plane holds more, which asks a page", () => {
		plane([]);
		slotOp("explorer.info", { info: INFO });
		draw();
		cards("c1");
		const more = () =>
			[...host.querySelectorAll("button")].find((b) => b.textContent === "Show more");
		expect(more()).toBeUndefined();
		act(() => {
			tree.write(explorerPath(PATH).map((seg) => [seg, null]));
			tree.setProps(explorerPath(PATH), { more: true });
		});
		act(() => more()?.click());
		flushOutbox();
		expect(sent.map((f) => f.payload)).toContainEqual({ event: "explorer.page", slot: PLANE });
	});

	it("offers no restart and sends nothing on its own", () => {
		plane([]);
		slotOp("explorer.info", { info: INFO });
		draw();
		flushOutbox();
		expect(VIEWER_ROWS[header.viewer as ViewerKind]).not.toContain("run");
		// Only the rows it draws are asked for: no action.
		const notifies = sent.filter((f) => f.op === "notify");
		expect(notifies.filter((f) => (f.payload as { event?: string }).event !== "watch")).toEqual([]);
	});

	it("waits for its facts, then keeps them while new ones are on their way", () => {
		plane([]);
		draw();
		expect(explorer()?.querySelector('[aria-busy="true"]')).not.toBeNull();
		expect(explorer()?.textContent).toContain("No cells in this plane");
		slotOp("explorer.info", { info: { ...INFO, cells: 0 } });
		expect(explorer()?.textContent).toContain("nuverse.workers");
		slotOp("explorer.info", { info: null });
		expect(explorer()?.textContent).toContain("nuverse.workers");
	});

	it("leaves a plane of class web to its PlaneRef, with its restart", () => {
		plane(["web"]);
		draw();
		expect(explorer()).toBeNull();
		expect(typeof header.onRestart).toBe("function");
		expect(header.edit).toMatchObject({ name: "Workers", icon: "" });
		expect(VIEWER_ROWS[header.viewer as ViewerKind]).toEqual(["edit", "run"]);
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
