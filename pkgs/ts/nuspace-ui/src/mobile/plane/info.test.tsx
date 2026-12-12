// The phone's menus off a plane screen: the plane's ⋯ (./PlaneMenu.tsx) and a
// cell's options (./CellMenu.tsx). Kit menus in touch mode, so each opens as
// the kit's bottom sheet. The answers land on the pane node as they do for
// desktop's menus; the rows are desktop's plane menu with the phone's policy.

import { TooltipProvider, TouchProvider, tree } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { confirm } from "../../core/confirm";
import { notifyOp } from "../../core/wire";
import { PlaneDialog } from "../../menu/PlaneDialog";
import { applyPaneWrite, panePath } from "../../pane/state";
import type { Cell } from "../../plane/types";
import { openAddPlane } from "../../sidebar/add";
import { CellMenu } from "./CellMenu";
import { editingNow } from "./editing";
import { PlaneMenu } from "./PlaneMenu";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

vi.mock("../../core/wire", async (wire) => ({
	...(await wire<typeof import("../../core/wire")>()),
	notifyOp: vi.fn(),
}));

vi.mock("../../sidebar/add", async (add) => ({
	...(await add<typeof import("../../sidebar/add")>()),
	openAddPlane: vi.fn(),
}));

vi.mock("../../core/confirm", async (c) => ({
	...(await c<typeof import("../../core/confirm")>()),
	confirm: vi.fn(() => Promise.resolve(true)),
}));

const VIEWER = ["viewer"];
const PLANE = "p_jobs";
const PANE = panePath(VIEWER, PLANE);

const HEAD = {
	op: "set_head",
	title: "Jobs",
	icon: "emoji:🌱",
	system: false,
	editable: true,
	width: "board",
};

let host: HTMLDivElement;
let root: Root;

/** One write onto the pane's node, through its own write body. */
function land(payload: Record<string, unknown>) {
	act(() => {
		tree.getState().write(PANE.map((s) => [s, null]));
		const props = { ...(tree.getState().getIn(PANE)?.props ?? {}) };
		applyPaneWrite(props, payload);
		tree.getState().setProps(PANE, props);
	});
}

function draw(node: React.ReactNode) {
	act(() => {
		root.render(
			<TouchProvider value>
				<TooltipProvider>{node}</TooltipProvider>
			</TouchProvider>,
		);
	});
}

const sheet = () => document.querySelector('[data-slot="bottom-sheet-content"]');

/** The label and value rows the sheet shows, as "label: value". */
function details(): string[] {
	return [...(sheet()?.querySelectorAll("dt") ?? [])].map(
		(dt) => `${dt.textContent}: ${dt.nextElementSibling?.textContent ?? ""}`,
	);
}

/** The sheet's menu rows, by their text. */
function rows(): string[] {
	return [...(sheet()?.querySelectorAll("[data-slot$=-item]") ?? [])].map(
		(e) => e.textContent?.trim() ?? "",
	);
}

function tap(text: string) {
	const el = [...(sheet()?.querySelectorAll<HTMLElement>("[data-slot$=-item]") ?? [])].find((e) =>
		e.textContent?.trim().startsWith(text),
	);
	expect(el, text).toBeDefined();
	act(() => el?.click());
}

beforeEach(() => {
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
	vi.mocked(notifyOp).mockClear();
	vi.mocked(confirm).mockClear();
	vi.mocked(openAddPlane).mockClear();
	window.history.replaceState(null, "", `/c/@${PLANE}`);
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
	document.body.innerHTML = "";
	tree.getState().remove(VIEWER);
	window.history.replaceState(null, "", "/");
});

describe("the plane's ⋯ menu", () => {
	const open = (onOpenChange = () => {}) =>
		draw(
			<>
				<PlaneMenu
					stagePath={VIEWER}
					planeId={PLANE}
					place="solo"
					open
					onOpenChange={onOpenChange}
				/>
				<PlaneDialog />
			</>,
		);

	it("is desktop's plane menu in the sheet: head, facts, run, links, opens, actions, edits", () => {
		land(HEAD);
		open();
		// Asked for as it opened, on the pane's own node.
		expect(notifyOp).toHaveBeenCalledWith(PANE, "plane.info", {});
		land({
			op: "set_plane_info",
			info: {
				plane_id: PLANE,
				label: "Jobs",
				cells: 3,
				children: 2,
				created_at: 10,
				run: { id: "" },
			},
		});
		expect(details().map((d) => d.split(":")[0])).toEqual([
			"Spec",
			"Cells",
			"Planes",
			"Edited",
			"Created",
		]);
		expect(sheet()?.textContent).toContain("Not running in this pane");
		expect(rows()).toEqual([
			`${PLANE}Copy`,
			"Copy permalink",
			"Open in a new desk",
			"Restart",
			"Delete plane",
			"Rename…",
			"Change icon…",
			"Add plane inside",
		]);
	});

	it("has no desktop rows, no Close, no view flags and no key hints", () => {
		land(HEAD);
		open();
		const text = rows().join("|");
		expect(text).not.toContain("Open to the side");
		expect(text).not.toContain("Open in tray");
		expect(text).not.toContain("Close");
		expect(text).not.toContain("Editable");
		expect(sheet()?.querySelector("kbd")).toBeNull();
	});

	it("offers no delete on a system plane", () => {
		land({ ...HEAD, system: true });
		open();
		expect(rows()).not.toContain("Delete plane");
	});

	it("offers Edit cells once the plane has cells, entering the mode", () => {
		land(HEAD);
		land({ op: "set_order", cells: [{ id: "c1", name: "" }], layout: [] });
		land({ op: "set_cell", cell: { id: "c1", source: "", draws: true, classes: [] } });
		open();
		tap("Edit cells");
		expect(editingNow()).toBe(PLANE);
	});

	it("restarts the plane on its own node and closes", () => {
		land(HEAD);
		const onOpenChange = vi.fn();
		open(onOpenChange);
		tap("Restart");
		expect(notifyOp).toHaveBeenCalledWith(PANE, "plane.restart", {});
		expect(onOpenChange).toHaveBeenCalledWith(false);
	});

	it("adds a plane inside this one, opened in this pane", () => {
		land(HEAD);
		open();
		tap("Add plane inside");
		expect(openAddPlane).toHaveBeenCalledWith({ parent: PLANE, pane: PLANE });
	});

	it("renames in the plane dialog, the pane's ops", () => {
		land(HEAD);
		open();
		tap("Rename…");
		const input = document.querySelector<HTMLInputElement>(`[data-plane-dialog="${PLANE}"] input`);
		expect(input?.value).toBe("Jobs");
	});

	it("asks before a delete, then deletes on the pane's node", async () => {
		land(HEAD);
		open();
		tap("Delete plane");
		expect(confirm).toHaveBeenCalledOnce();
		await act(async () => {});
		expect(notifyOp).toHaveBeenCalledWith(PANE, "plane.delete", {});
	});
});

describe("a cell's options", () => {
	const cell: Cell = {
		id: "c1",
		name: "welcome",
		source: "",
		draws: true,
		classes: [],
		status: { state: "idle", error: null },
	} as unknown as Cell;

	function open(editable: boolean, onDelete = vi.fn()) {
		draw(
			<CellMenu
				panePath={PANE}
				cell={cell}
				editable={editable}
				onClose={() => {}}
				onRestart={() => {}}
				onSource={() => {}}
				onDelete={onDelete}
			/>,
		);
	}

	it("shows desktop's facts and last run over the actions", () => {
		land(HEAD);
		land({
			op: "set_cell_info",
			info: {
				cell_id: "c1",
				name: "welcome",
				version: 2,
				created_at: 10,
				run: {
					id: "r1",
					version: 2,
					by: "nav",
					started_at: 20,
					ended_at: 21,
					exit: "ok",
				},
			},
		});
		open(true);
		const labels = details().map((d) => d.split(":")[0]);
		expect(labels.slice(0, 4)).toEqual(["Name", "Version", "Edited", "Created"]);
		expect(labels).toContain("Exit");
		expect(details()).toContain("By: nav");
		expect(rows()).toEqual(["Restart", "Copy id", "View source", "Delete"]);
		// The facts come first.
		const dl = sheet()?.querySelector("dl");
		const first = sheet()?.querySelector("[data-slot$=-item]");
		expect(
			dl && first && dl.compareDocumentPosition(first) & Node.DOCUMENT_POSITION_FOLLOWING,
		).toBeTruthy();
	});

	it("offers no delete where the plane cannot be written", () => {
		land(HEAD);
		open(false);
		expect(rows()).toEqual(["Restart", "Copy id", "View source"]);
	});

	it("asks before a delete", async () => {
		land(HEAD);
		const onDelete = vi.fn();
		open(true, onDelete);
		tap("Delete");
		expect(confirm).toHaveBeenCalledOnce();
		await act(async () => {});
		expect(onDelete).toHaveBeenCalledWith("c1");
	});
});
