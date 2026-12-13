// The phone's menus off a plane screen: the plane's ⋯ (./PlaneMenu.tsx) and a
// cell's options (./CellMenu.tsx). Kit menus in touch mode, so each opens as
// the kit's bottom sheet. Each asks SpaceRef `info` as it opens and every
// write is a SpaceRef core op, as desktop's menus; the rows are desktop's
// plane menu with the phone's policy.

import type { TreeFrame } from "@nustackdev/ui-core";
import { flushOutbox, TooltipProvider, TouchProvider, tree } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { confirm } from "../../core/confirm";
import { PlaneDialog } from "../../menu/PlaneDialog";
import type { Cell } from "../../plane/types";
import { openAddPlane } from "../../sidebar/add";
import { SPACE } from "../../space/store";
import { mountSpace, spaceOp } from "../../space/testing";
import { CellMenu } from "./CellMenu";
import { PlaneMenu } from "./PlaneMenu";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

vi.mock("../../sidebar/add", async (add) => ({
	...(await add<typeof import("../../sidebar/add")>()),
	openAddPlane: vi.fn(),
}));

vi.mock("../../core/confirm", async (c) => ({
	...(await c<typeof import("../../core/confirm")>()),
	confirm: vi.fn(() => Promise.resolve(true)),
}));

const SHELL = ["shell"];
const PLANE = "p_jobs";

let host: HTMLDivElement;
let root: Root;
let sent: TreeFrame[] = [];

/** The plane's node, as the slot driver feeds it. */
function plane(extra: Record<string, unknown> = {}) {
	act(() =>
		spaceOp("set_nodes", {
			nodes: [
				{
					id: PLANE,
					kind: "plane",
					name: "jobs",
					title: "Jobs",
					icon: "emoji:🌱",
					classes: ["web"],
					parent: "space",
					...extra,
				},
			],
		}),
	);
}

/** Every event sent, `[ref, payload]`. */
function events(): [unknown, Record<string, unknown>][] {
	flushOutbox();
	return sent.map((f) => [f.ref, f.payload as Record<string, unknown>]);
}

/** The server's answer to the last `info` ask. */
function answer(value: Record<string, unknown>) {
	const ask = events()
		.map(([, p]) => p)
		.filter((p) => p.event === "info")
		.at(-1);
	act(() => spaceOp("answer", { token: ask?.token, value }));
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
	sent = [];
	tree.getState().setSender((f) => sent.push(f));
	tree.getState().setWatchAll(true);
	mountSpace();
	vi.mocked(confirm).mockClear();
	vi.mocked(openAddPlane).mockClear();
	window.history.replaceState(null, "", `/c/@${PLANE}`);
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
	document.body.innerHTML = "";
	tree.getState().remove(SHELL);
	tree.getState().remove(SPACE);
	tree.getState().setSender(null);
	tree.getState().setWatchAll(false);
	window.history.replaceState(null, "", "/");
});

describe("the plane's ⋯ menu", () => {
	const open = (onOpenChange = () => {}) =>
		draw(
			<>
				<PlaneMenu shell={SHELL} planeId={PLANE} place="solo" open onOpenChange={onOpenChange} />
				<PlaneDialog />
			</>,
		);

	it("is desktop's plane menu in the sheet: head, facts, run, links, opens, actions, edits", () => {
		plane();
		open();
		// Asked SpaceRef as it opened, with the slot whose run.
		expect(events().map(([, p]) => p)).toEqual([
			expect.objectContaining({ event: "info", id: PLANE, parent: "space", slot: PLANE }),
		]);
		answer({
			plane_id: PLANE,
			label: "Jobs",
			cells: 3,
			children: 2,
			created_at: 10,
			run: { id: "" },
		});
		expect(details().map((d) => d.split(":")[0])).toEqual([
			"Spec",
			"Cells",
			"Planes",
			"Edited",
			"Created",
		]);
		expect(sheet()?.textContent).toContain("Not running here");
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
		plane();
		open();
		const text = rows().join("|");
		expect(text).not.toContain("Open to the side");
		expect(text).not.toContain("Open in tray");
		expect(text).not.toContain("Close");
		expect(text).not.toContain("Editable");
		expect(sheet()?.querySelector("kbd")).toBeNull();
	});

	it("offers no delete on a system plane", () => {
		plane({ system: true });
		open();
		expect(rows()).not.toContain("Delete plane");
	});

	it("restarts its slot through the shell and closes", () => {
		plane();
		const onOpenChange = vi.fn();
		open(onOpenChange);
		tap("Restart");
		expect(events().at(-1)).toEqual([SHELL, { event: "slot.restart", slot: PLANE }]);
		expect(onOpenChange).toHaveBeenCalledWith(false);
	});

	it("adds a plane inside this one, opened in this slot", () => {
		plane();
		open();
		tap("Add plane inside");
		expect(openAddPlane).toHaveBeenCalledWith({ parent: PLANE, pane: PLANE, tray: false });
	});

	it("renames in the plane dialog", () => {
		plane();
		open();
		tap("Rename…");
		const input = document.querySelector<HTMLInputElement>(`[data-plane-dialog="${PLANE}"] input`);
		expect(input?.value).toBe("Jobs");
	});

	it("asks before a delete, then sends SpaceRef's remove", async () => {
		plane();
		open();
		tap("Delete plane");
		expect(confirm).toHaveBeenCalledOnce();
		await act(async () => {});
		expect(events().at(-1)).toEqual([SPACE, { event: "remove", ids: [PLANE], parent: "space" }]);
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

	function open(removable: boolean, onDelete = vi.fn()) {
		draw(
			<CellMenu
				plane={PLANE}
				slot={PLANE}
				cell={cell}
				removable={removable}
				onClose={() => {}}
				onRestart={() => {}}
				onSource={() => {}}
				onDelete={onDelete}
			/>,
		);
	}

	it("shows desktop's facts and last run over the actions", () => {
		open(true);
		answer({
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
		});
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
		open(false);
		expect(rows()).toEqual(["Restart", "Copy id", "View source"]);
	});

	it("asks before a delete", async () => {
		const onDelete = vi.fn();
		open(true, onDelete);
		tap("Delete");
		expect(confirm).toHaveBeenCalledOnce();
		await act(async () => {});
		expect(onDelete).toHaveBeenCalledWith("c1");
	});
});
