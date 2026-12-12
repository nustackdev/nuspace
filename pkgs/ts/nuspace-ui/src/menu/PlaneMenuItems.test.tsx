// The plane menu, rendered in jsdom with plain parts: the same groups in the
// same order in every place, the same open rows in every place and every
// state, each place showing only its own other rows, each kind
// of plane (one that draws itself, the explorer's, system) only its viewer's,
// the id row that copies, the links with the slot's params, a plane that has
// not landed, the info asked SpaceRef for as it opens, Rename... opening the plane dialog, and the
// phone's menu: no desktop rows, its moves run through its leave, Edit cells.

import type { TreeFrame } from "@nustackdev/ui-core";
import { flushOutbox, tree } from "@nustackdev/ui-kit";
import type * as React from "react";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { currentRoute, resetRouter, setDesks, setRoles } from "../core/router";
import { DESKTOP_MOVES } from "../desk/open";
import { SPACE } from "../space/store";
import { mountSpace, spaceOp } from "../space/testing";
import { closeTrayPane, getTrays, trayPlane } from "../tray/store";
import { PlaneDialog } from "./PlaneDialog";
import {
	COPY_LINK,
	COPY_PERMALINK,
	OPEN_ROWS,
	PLACE_ROWS,
	type Place,
	PlaneMenuItems,
	type PlaneMenuProps,
	VIEWER_ROWS,
} from "./PlaneMenuItems";
import type { MenuParts } from "./parts";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

// The facts are asked for as the list mounts: SpaceRef `info` frames.
let sent: TreeFrame[] = [];
const asks = () => {
	flushOutbox();
	return sent.map((f) => f.payload as Record<string, unknown>).filter((p) => p.event === "info");
};

let host: HTMLDivElement;
let root: Root;
const writeText = vi.fn(() => Promise.resolve());

beforeEach(() => {
	window.history.replaceState({}, "", "/");
	resetRouter();
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
	writeText.mockClear();
	sent = [];
	tree.getState().setSender((f) => sent.push(f));
	tree.getState().setWatchAll(true);
	mountSpace();
	Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
	// The writeText spy is the secure-page path: jsdom is not one.
	Object.defineProperty(window, "isSecureContext", { value: true, configurable: true });
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
	for (const id of getTrays().order) closeTrayPane(id);
	tree.getState().setSender(null);
	tree.getState().setWatchAll(false);
	tree.getState().remove(SPACE);
});

/** Plain parts, so the rows render without a menu open: an item is a button, a label a div. */
const parts: MenuParts = {
	Item: ({ children, onSelect, disabled, ...rest }) => (
		<button
			type="button"
			disabled={disabled}
			aria-label={(rest as { "aria-label"?: string })["aria-label"]}
			onClick={(e: React.MouseEvent) => onSelect?.(e.nativeEvent)}
		>
			{children}
		</button>
	),
	Separator: () => <hr />,
	Shortcut: ({ children }) => (children ? <kbd>{children}</kbd> : null),
	Label: ({ children }) => <div data-part="label">{children}</div>,
};

/** The server's answer to the last `info` ask, landed in the space store. */
function landInfo(info: Record<string, unknown>) {
	const token = asks().at(-1)?.token;
	act(() => spaceOp("answer", { token, value: info }));
}

/** Every action a place could hand, so what shows is the place's choice. */
function all(place: Place): PlaneMenuProps {
	const act = () => {};
	return {
		planeId: "p1",
		place,
		title: "Notes",
		icon: "",
		names: ["Work", "Notes"],
		params: () => ({ run: "42" }),
		info: place === "sidebar" ? { parent: "space" } : { parent: "space", slot: "p1" },
		viewer: place === "sidebar" ? undefined : "plane",
		close: act,
		add: act,
		edit: { name: "Notes", icon: "", rename: act, setIcon: act },
		restart: act,
		view: { values: { editable: true, width: "doc" }, onChange: act },
		remove: act,
		desktop: DESKTOP_MOVES,
	};
}

/** The phone's menu at `place`: no desktop moves handed. */
function phone(place: Place): PlaneMenuProps {
	return { ...all(place), desktop: undefined };
}

function draw(props: PlaneMenuProps) {
	act(() => root.render(<PlaneMenuItems parts={parts} {...props} />));
}

/** A row's name: its aria-label, a switch's label, else its text. */
function label(b: HTMLButtonElement): string {
	return (
		b.getAttribute("aria-label") ?? b.querySelector("span span")?.textContent ?? b.textContent ?? ""
	);
}

/** The menu as groups between separators: each its rows, "(run)" for the run's facts. */
function groups(): string[][] {
	const out: string[][] = [[]];
	for (const el of host.querySelectorAll("hr, button, [data-part=label]")) {
		// A switch is a button inside its row's: the row is the item.
		if (el.parentElement?.closest("button")) continue;
		if (el.tagName === "HR") out.push([]);
		else if (el.tagName === "BUTTON") out.at(-1)?.push(label(el as HTMLButtonElement));
		else if (el.textContent?.startsWith("Run")) out.at(-1)?.push("(run)");
	}
	return out;
}

const row = (text: string) =>
	[...host.querySelectorAll<HTMLButtonElement>("button")].find((b) => label(b) === text);

const INFO = ["Copy plane ID"];
const RUN = [...INFO, "(run)"];
const LINKS = [COPY_LINK, COPY_PERMALINK];
const PLANE = ["Rename…", "Change icon…", "Add plane inside"];
const VIEW = ["Editable", "Doc", "Board", "Full"];
const DELETE = "Delete plane";
const OPEN = ["Open", "Open in full", "Open to the side", "Open in a new desk", "Open in tray"];
// A tree row's Open is full: no Open in full beside it. Elsewhere no Open: the plane is open.
const TREE_OPEN = OPEN.filter((r) => r !== "Open in full");
const PANE_OPEN = OPEN.filter((r) => r !== "Open");

// The target: what each place shows with every action handed, in order:
// info, links, opens, actions, edits.
const TABLE: Record<Place, string[][]> = {
	sidebar: [INFO, LINKS, TREE_OPEN, [DELETE], PLANE],
	strip: [RUN, LINKS, PANE_OPEN, ["Restart", "Close", DELETE], [...PLANE, ...VIEW]],
	item: [RUN, LINKS, PANE_OPEN, ["Restart", "Close", DELETE], [...PLANE, ...VIEW]],
	solo: [RUN, LINKS, PANE_OPEN, ["Restart", DELETE], [...PLANE, ...VIEW]],
	tray: [RUN, LINKS, PANE_OPEN, ["Restart", "Close", DELETE], [...PLANE, ...VIEW]],
};

describe("the plane menu, place by place", () => {
	it.each(Object.keys(TABLE) as Place[])("%s: its groups and rows, in order", (place) => {
		draw(all(place));
		expect(groups()).toEqual(TABLE[place]);
	});

	it("labels the open rows from one table, every one an Open, never a Move", () => {
		expect(Object.values(OPEN_ROWS)).toEqual(OPEN);
		for (const label of Object.values(OPEN_ROWS)) expect(label.startsWith("Open")).toBe(true);
		expect(PLACE_ROWS.sidebar.close).toBeUndefined();
		expect(PLACE_ROWS.solo.close).toBeUndefined();
		expect(PLACE_ROWS.sidebar.view).toBeUndefined();
		expect(PLACE_ROWS.tray.view).toBe("View");
	});

	it("shows a place's own row only where the place hands its action", () => {
		draw({ ...all("solo"), restart: undefined, remove: null, view: undefined });
		expect(row("Restart")).toBeUndefined();
		expect(row("Delete plane")).toBeUndefined();
		expect(row("Editable")).toBeUndefined();
	});

	it("gives a plane that has not landed its head, its links and Close only", () => {
		draw({ ...all("strip"), landed: false, names: null });
		expect(groups()).toEqual([INFO, [COPY_PERMALINK], ["Close"]]);
		expect(asks()).toEqual([]);
	});
});

// The target: what each kind of plane shows in a strip pane, every action
// handed. A system plane hands no delete, as its pane does; it keeps
// Rename... and Change icon..., which the server allows it.
const KINDS: Record<string, [Partial<PlaneMenuProps>, string[][]]> = {
	plane: [{}, TABLE.strip],
	explorer: [
		{ viewer: "explorer" },
		[INFO, LINKS, PANE_OPEN, ["Close", DELETE], ["Add plane inside"]],
	],
	system: [{ remove: null }, [RUN, LINKS, PANE_OPEN, ["Restart", "Close"], [...PLANE, ...VIEW]]],
	"system explorer": [
		{ viewer: "explorer", remove: null },
		[INFO, LINKS, PANE_OPEN, ["Close"], ["Add plane inside"]],
	],
};

describe("the plane menu, plane by plane", () => {
	it.each(Object.keys(KINDS))("%s: its groups and rows, in order", (kind) => {
		const [more, want] = KINDS[kind];
		draw({ ...all("strip"), ...more });
		expect(groups()).toEqual(want);
	});

	it("gives a plane that draws itself every viewer row, the explorer's none", () => {
		expect(VIEWER_ROWS.plane).toEqual(["edit", "run", "view"]);
		expect(VIEWER_ROWS.explorer).toEqual([]);
	});

	it("goes by the place alone where the viewer is not known: a tree row", () => {
		draw({ ...all("sidebar"), viewer: undefined });
		expect(row("Rename…")).toBeDefined();
		expect(row("Editable")).toBeUndefined();
	});
});

describe("the plane menu's head and links", () => {
	it("names the plane with its path, and copies its id in place", async () => {
		draw(all("sidebar"));
		expect(host.textContent).toContain("Notes");
		expect(host.textContent).toContain("/Work/Notes");
		await act(async () => row("Copy plane ID")?.click());
		expect(writeText).toHaveBeenLastCalledWith("p1");
		expect(row("Copy plane ID")?.textContent).toContain("Copied");
	});

	it("copies the path link and the permalink with the place's params", async () => {
		draw(all("strip"));
		await act(async () => row(COPY_LINK)?.click());
		expect(writeText).toHaveBeenLastCalledWith(`${window.location.origin}/c/Work/Notes?run=42`);
		await act(async () => row(COPY_PERMALINK)?.click());
		expect(writeText).toHaveBeenLastCalledWith(`${window.location.origin}/c/@p1?run=42`);
	});

	it("asks SpaceRef for the plane's info as it opens: with its slot on a slot, without on a tree row", () => {
		draw(all("strip"));
		expect(asks()).toMatchObject([{ id: "p1", parent: "space", slot: "p1" }]);
		act(() => root.render(null));
		draw(all("sidebar"));
		expect(asks()).toHaveLength(2);
		expect(asks()[1]).toMatchObject({ id: "p1", parent: "space" });
		expect(asks()[1].slot).toBeUndefined();
	});

	it("shows the facts on a tree row once they land, and no run", () => {
		draw(all("sidebar"));
		landInfo({ plane_id: "p1", spec: "", label: "", cells: 3, children: 0 });
		expect(host.textContent).toContain("Cells");
		expect(host.textContent).not.toContain("Run");
	});

	it("shows an answer about another plane as loading", () => {
		draw(all("sidebar"));
		landInfo({ plane_id: "p2", cells: 3 });
		expect(host.textContent).not.toContain("Cells");
	});
});

describe("the plane menu's Rename and Change icon", () => {
	it("open the plane dialog on the name, writing the place's way", () => {
		const dialogHost = document.createElement("div");
		document.body.append(dialogHost);
		const dialogRoot = createRoot(dialogHost);
		act(() => dialogRoot.render(<PlaneDialog />));
		const rename = vi.fn();
		draw({ ...all("sidebar"), edit: { name: "Notes", icon: "", rename, setIcon: () => {} } });
		act(() => row("Rename…")?.click());
		const input = document.querySelector<HTMLInputElement>('[data-plane-dialog="p1"] input');
		expect(input?.value).toBe("Notes");
		act(() => dialogRoot.unmount());
		dialogHost.remove();
	});

	it("are left out where the plane takes no edit", () => {
		draw({ ...all("strip"), edit: undefined });
		expect(row("Rename…")).toBeUndefined();
		expect(row("Change icon…")).toBeUndefined();
	});
});

/** The open group's rows as drawn. */
function openGroup(): string[] {
	return groups().find((g) => g.some((r) => r.startsWith("Open"))) ?? [];
}

describe("the plane menu's open rows, state by state", () => {
	// Plane p1: not on screen, full, in the current desk's item, in the tray.
	const STATES: Record<string, () => void> = {
		none: () => window.history.replaceState({}, "", "/c/@other"),
		full: () => window.history.replaceState({}, "", "/c/@p1"),
		desk: () => {
			const original = { plane: "p1", params: {} };
			setDesks({ desk0001: { name: "W", items: [{ id: "pitem1", kind: "plane", original }] } });
			window.history.replaceState({}, "", "/d/desk0001/pitem1");
		},
		tray: () => {
			window.history.replaceState({}, "", "/c/@other");
			trayPlane({ plane: "p1", params: {} });
		},
	};

	// The obvious diagonal: the row of the spot the plane is in already goes.
	// Open is a tree row's alone, so it is drawn in the sidebar only.
	const ROWS: Record<string, string[]> = {
		none: OPEN,
		full: ["Open", "Open to the side", "Open in a new desk", "Open in tray"],
		desk: ["Open", "Open in full", "Open in tray"],
		tray: ["Open", "Open in full", "Open to the side", "Open in a new desk"],
	};
	// The phone has neither desktop row: no Open to the side, no Open in tray.
	const onPhone = (rows: string[]) =>
		rows.filter((r) => r !== "Open to the side" && r !== "Open in tray");

	it.each(Object.keys(STATES))("%s: its rows, the same in every place", (state) => {
		setRoles({ home: "home", settings: "", search: "" });
		STATES[state]();
		for (const place of Object.keys(TABLE) as Place[]) {
			draw(all(place));
			const want = ROWS[state].filter((r) =>
				place === "sidebar" ? r !== "Open in full" : r !== "Open",
			);
			expect(openGroup(), `${state} ${place}`).toEqual(want);
		}
		draw(phone("solo"));
		expect(openGroup(), `${state} phone`).toEqual(onPhone(ROWS[state]).filter((r) => r !== "Open"));
		draw(phone("sidebar"));
		expect(openGroup(), `${state} phone tree`).toEqual(
			onPhone(ROWS[state]).filter((r) => r !== "Open in full"),
		);
	});

	it("leaves out Open in tray for home's own plane shown full, and only then", () => {
		setRoles({ home: "p1", settings: "", search: "" });
		window.history.replaceState({}, "", "/c/@p1");
		draw(all("solo"));
		expect(openGroup()).toEqual(["Open to the side", "Open in a new desk"]);
		draw(phone("solo"));
		expect(openGroup()).toEqual(["Open in a new desk"]);
		window.history.replaceState({}, "", "/c/@other");
		draw(all("solo"));
		expect(openGroup()).toEqual(PANE_OPEN);
	});

	it("goes where the plane is: Open in tray trays it, Open in full takes it out", () => {
		setRoles({ home: "home", settings: "", search: "" });
		STATES.none();
		draw(all("sidebar"));
		act(() => row("Open in tray")?.click());
		expect(getTrays().order).toEqual(["p1"]);
		act(() => trayPlane({ plane: "p2", params: {} }));
		draw(all("tray"));
		expect(row("Open")).toBeUndefined();
		act(() => row("Open in full")?.click());
		expect(getTrays().order).toEqual(["p2"]);
		expect(currentRoute()).toMatchObject({ kind: "solo", plane: "p1" });
	});

	it("opens full from a tree row's Open, as its click does, its tray window closed", () => {
		setRoles({ home: "home", settings: "", search: "" });
		STATES.tray();
		act(() => trayPlane({ plane: "p2", params: {} }));
		draw(all("sidebar"));
		act(() => row("Open")?.click());
		expect(getTrays().order).toEqual(["p2"]);
		expect(currentRoute()).toMatchObject({ kind: "solo", plane: "p1" });
	});
});

describe("the plane menu on the phone", () => {
	it("runs an open row's move through the place's leave", () => {
		setRoles({ home: "home", settings: "", search: "" });
		window.history.replaceState({}, "", "/c/@other");
		const moves: (() => void)[] = [];
		draw({ ...phone("sidebar"), leave: (move) => moves.push(move) });
		act(() => row("Open")?.click());
		expect(currentRoute()).toMatchObject({ kind: "solo", plane: "other" });
		expect(moves).toHaveLength(1);
		act(() => moves[0]());
		expect(currentRoute()).toMatchObject({ kind: "solo", plane: "p1" });
	});

	it("adds Edit cells to the edits where the place hands it", () => {
		const editCells = vi.fn();
		draw({ ...phone("solo"), view: undefined, editCells });
		expect(groups().at(-1)).toEqual([...PLANE, "Edit cells"]);
		act(() => row("Edit cells")?.click());
		expect(editCells).toHaveBeenCalledOnce();
		draw({ ...phone("solo"), view: undefined });
		expect(row("Edit cells")).toBeUndefined();
	});
});
