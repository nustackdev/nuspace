// The inspector in a pane, rendered in jsdom: a head saying `inspector`
// picks it, it draws the plane's info, prog and cells read-only, holds its
// info through the menu's clear, offers no restart, no rename and no icon
// change, and sends nothing on its own. A head saying `web` keeps the web
// viewer, and its header takes the rename and the icon.

import { TooltipProvider, tree } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setDesks, setRoles } from "../core/router";
import { notifyOp } from "../core/wire";
import { VIEWER_ROWS } from "../menu/PlaneMenuItems";
import { Pane } from "../pane/Pane";
import { applyPaneWrite, clearPanePlaneInfo, panePath } from "../pane/state";
import type { ViewerKind } from "../plane/types";
import { viewerFor } from "./Viewer";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
globalThis.ResizeObserver ??= class {
	observe() {}
	unobserve() {}
	disconnect() {}
} as unknown as typeof ResizeObserver;

// What the header's plane menu was handed: its restart row follows
// `restart`, Rename... and Change icon... follow `edit`, each only where
// the plane's `viewer` takes it (../menu/PlaneMenuItems.tsx `VIEWER_ROWS`).
const header = vi.hoisted(() => ({
	onRestart: undefined as unknown,
	edit: undefined as unknown,
	viewer: undefined as unknown,
}));
vi.mock("../pane/PaneHeader", () => ({
	PaneHeader: (props: { menu: { restart?: () => void; edit?: unknown; viewer?: unknown } }) => {
		header.onRestart = props.menu.restart;
		header.edit = props.menu.edit;
		header.viewer = props.menu.viewer;
		return null;
	},
}));
// Every op a pane sends goes through here.
vi.mock("../core/wire", async (orig) => ({
	...(await orig<typeof import("../core/wire")>()),
	notifyOp: vi.fn(),
}));

const VIEWER = ["viewer"];
const PLANE = "p1";

let host: HTMLDivElement;
let root: Root;

function land(payload: Record<string, unknown>) {
	act(() => {
		const path = panePath(VIEWER, PLANE);
		tree.getState().write(path.map((s) => [s, null]));
		const props = { ...(tree.getState().getIn(path)?.props ?? {}) };
		applyPaneWrite(props, payload);
		tree.getState().setProps(path, props);
	});
}

/**
 * The pane's cells as the server ships them: the order, then the loaded set,
 * then each loaded cell's row. An inspector pane runs nothing, so its server
 * loads none (`loaded` false, a bare row); one marked loaded here is drawn
 * whole, as a web pane's would be.
 */
function landCells(cells: { id: string; name: string; loaded?: boolean }[]) {
	land({ op: "set_order", cells: cells.map(({ id, name }) => ({ id, name })), layout: [] });
	const loaded = cells.filter((c) => c.loaded !== false);
	land({ op: "set_loaded", cells: loaded.map((c) => c.id) });
	for (const { name: _name, loaded: _loaded, ...cell } of loaded) land({ op: "set_cell", cell });
}

function head(viewer: "web" | "inspector") {
	land({
		op: "set_head",
		title: "Workers",
		icon: "",
		system: false,
		editable: true,
		width: "doc",
		viewer,
	});
}

const CELLS = [
	{ id: "c1", name: "poll-feed", source: "nu.print(1)", draws: false, classes: ["job"] },
	{ id: "c2", name: "tidy-up", source: "", draws: false, classes: [] },
];

const INFO = {
	plane_id: PLANE,
	spec: "nuverse.workers",
	label: "Workers",
	prog: "core.mp(cells)",
	classes: ["batch"],
	cells: 2,
	children: 1,
	created_at: 1_700_000_000,
	modified_at: 1_700_000_100,
	run: { id: "" },
};

function draw() {
	act(() => {
		root.render(
			<TooltipProvider>
				<Pane
					stagePath={VIEWER}
					at={{ kind: "solo" }}
					paneId={PLANE}
					planeId={PLANE}
					cellSpecs={[]}
					focused
				/>
			</TooltipProvider>,
		);
	});
}

const inspector = () => host.querySelector('[data-viewer="inspector"]');

beforeEach(() => {
	setDesks({});
	setRoles({ home: "", settings: "", search: "" });
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
	vi.mocked(notifyOp).mockClear();
	header.onRestart = undefined;
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
	tree.getState().remove(VIEWER);
	vi.restoreAllMocks();
});

describe("viewerFor", () => {
	it("reads the head, the web viewer when it says nothing", () => {
		const plane = {
			plane_id: "x",
			title: "",
			meta: { editable: true, width: "doc" as const },
			cells: [],
		};
		expect(viewerFor(plane)).toBe("web");
		expect(viewerFor({ ...plane, viewer: "inspector" })).toBe("inspector");
	});
});

describe("the inspector", () => {
	it("draws the cells its server loads none of as cards by name, no source", () => {
		head("inspector");
		landCells(CELLS.map((c) => ({ ...c, loaded: false })));
		land({ op: "set_plane_info", info: INFO });
		draw();
		const text = inspector()?.textContent ?? "";
		expect(text).toContain("poll-feed");
		expect(text).not.toContain("nu.print(1)");
		expect(text).not.toContain("Empty");
		expect(inspector()?.querySelectorAll("[data-cell]").length).toBe(2);
	});

	it("draws a plane without ui read-only: info, prog and cells", () => {
		head("inspector");
		landCells(CELLS);
		land({ op: "set_plane_info", info: INFO });
		draw();
		const el = inspector();
		expect(el).not.toBeNull();
		const text = el?.textContent ?? "";
		// No title over it: the header names the plane.
		expect(el?.querySelector("h1")).toBeNull();
		for (const s of ["nuverse.workers", "Workers", "batch", "poll-feed", "tidy-up", "job"]) {
			expect(text).toContain(s);
		}
		expect(text).toContain("core.mp(cells)");
		expect(text).toContain("nu.print(1)");
		// Nothing to edit: no rename, no icon picker, no editable code.
		expect(el?.querySelector('[contenteditable="true"]')).toBeNull();
		expect(VIEWER_ROWS[header.viewer as ViewerKind]).not.toContain("edit");
		expect(el?.querySelectorAll("[data-cell]").length).toBe(2);
	});

	it("offers no restart and sends nothing on its own", () => {
		head("inspector");
		landCells(CELLS);
		land({ op: "set_plane_info", info: INFO });
		draw();
		expect(VIEWER_ROWS[header.viewer as ViewerKind]).not.toContain("run");
		expect(vi.mocked(notifyOp)).not.toHaveBeenCalled();
	});

	it("waits for its info, then keeps it through the menu's clear", () => {
		head("inspector");
		landCells([]);
		draw();
		expect(inspector()?.querySelector('[aria-busy="true"]')).not.toBeNull();
		expect(inspector()?.textContent).toContain("No cells in this plane");
		land({ op: "set_plane_info", info: { ...INFO, cells: 0 } });
		expect(inspector()?.textContent).toContain("nuverse.workers");
		act(() => clearPanePlaneInfo(panePath(VIEWER, PLANE)));
		expect(inspector()?.textContent).toContain("nuverse.workers");
	});

	it("leaves a plane with ui to the web viewer, with its restart", () => {
		head("web");
		landCells([]);
		draw();
		expect(inspector()).toBeNull();
		expect(typeof header.onRestart).toBe("function");
		expect(header.edit).toMatchObject({ name: "Workers", icon: "" });
		expect(VIEWER_ROWS[header.viewer as ViewerKind]).toEqual(["edit", "run", "view"]);
	});

	it("flips to the web viewer when the head says so", () => {
		head("inspector");
		landCells(CELLS);
		draw();
		expect(inspector()).not.toBeNull();
		head("web");
		expect(inspector()).toBeNull();
	});
});
