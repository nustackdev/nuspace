// The plane menu, rendered in jsdom with plain parts: the same groups in the
// same order in every place, each place showing only its own rows, each kind
// of plane (web, inspector, system) only its viewer's, the id row that
// copies, the links with the pane's params, a plane that has not landed, the
// info asked for as it opens, and Rename... opening the plane dialog.

import { tree } from "@nustackdev/ui-kit";
import type * as React from "react";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { applySidebarWrite } from "../sidebar/state";
import { PlaneDialog } from "./PlaneDialog";
import {
	COPY_LINK,
	COPY_PERMALINK,
	PLACE_ROWS,
	type Place,
	PlaneMenuItems,
	type PlaneMenuProps,
	VIEWER_ROWS,
} from "./PlaneMenuItems";
import type { MenuParts } from "./parts";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

// The facts are asked for as the list mounts, by the place's own ask.
const ask = vi.fn();

let host: HTMLDivElement;
let root: Root;
const writeText = vi.fn(() => Promise.resolve());

beforeEach(() => {
	window.history.replaceState({}, "", "/");
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
	writeText.mockClear();
	ask.mockClear();
	Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
	// The writeText spy is the secure-page path: jsdom is not one.
	Object.defineProperty(window, "isSecureContext", { value: true, configurable: true });
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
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

const PANE = ["viewer", "panes", "p1"];
const SIDEBAR = ["sidebar"];

/** The sidebar's answer to `plane.info`, landed on its node. */
function landInfo(info: Record<string, unknown>) {
	act(() => {
		tree.getState().write([[SIDEBAR[0], null]]);
		const props = { ...(tree.getState().getIn(SIDEBAR)?.props ?? {}) };
		applySidebarWrite(props, { op: "set_plane_info", info });
		tree.getState().setProps(SIDEBAR, props);
	});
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
		info: { path: place === "sidebar" ? SIDEBAR : PANE, ask },
		viewer: place === "sidebar" ? undefined : "web",
		open: act,
		side: act,
		tray: act,
		close: act,
		add: act,
		edit: { name: "Notes", icon: "", rename: act, setIcon: act },
		restart: act,
		view: { values: { editable: true, width: "doc" }, onChange: act },
		remove: act,
	};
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
const LINKS = [COPY_LINK, COPY_PERMALINK];
const PLANE = ["Add plane inside", "Rename…", "Change icon…"];
const VIEW = ["Editable", "Doc", "Board", "Full"];
const DELETE = ["Delete plane"];
const ELSEWHERE = ["Open in a new desk", "Open in new tab"];

// The target: what each place shows with every action handed, in order.
const TABLE: Record<Place, string[][]> = {
	sidebar: [INFO, LINKS, ["Open", "Open to the side", "Open in tray", ...ELSEWHERE], PLANE, DELETE],
	strip: [
		INFO,
		["(run)"],
		LINKS,
		["Move to tray", ...ELSEWHERE],
		["Close"],
		PLANE,
		["Restart plane"],
		VIEW,
		DELETE,
	],
	item: [
		INFO,
		["(run)"],
		LINKS,
		["Move to tray", ...ELSEWHERE],
		["Close"],
		PLANE,
		["Restart plane"],
		VIEW,
		DELETE,
	],
	solo: [
		INFO,
		["(run)"],
		LINKS,
		["Open to the side", "Move to tray", ...ELSEWHERE],
		PLANE,
		["Restart plane"],
		VIEW,
		DELETE,
	],
	tray: [
		INFO,
		["(run)"],
		LINKS,
		["Move to stage", "Move to the side", ...ELSEWHERE],
		["Close"],
		PLANE,
		["Restart plane"],
		VIEW,
		DELETE,
	],
};

describe("the plane menu, place by place", () => {
	it.each(Object.keys(TABLE) as Place[])("%s: its groups and rows, in order", (place) => {
		draw(all(place));
		expect(groups()).toEqual(TABLE[place]);
	});

	it("labels each place's own rows from one table", () => {
		expect(PLACE_ROWS.sidebar.tray).toBe("Open in tray");
		expect(PLACE_ROWS.strip.tray).toBe("Move to tray");
		expect(PLACE_ROWS.tray.open).toBe("Move to stage");
		expect(PLACE_ROWS.sidebar.close).toBeUndefined();
		expect(PLACE_ROWS.solo.close).toBeUndefined();
		expect(PLACE_ROWS.sidebar.view).toBeUndefined();
		expect(PLACE_ROWS.tray.view).toBe("View");
	});

	it("shows a row only where the place hands its action", () => {
		draw({ ...all("solo"), tray: undefined, restart: undefined, remove: null, view: undefined });
		expect(row("Move to tray")).toBeUndefined();
		expect(row("Restart plane")).toBeUndefined();
		expect(row("Delete plane")).toBeUndefined();
		expect(row("Editable")).toBeUndefined();
	});

	it("gives a plane that has not landed its head, its links and Close only", () => {
		draw({ ...all("strip"), landed: false, names: null });
		expect(groups()).toEqual([INFO, [COPY_PERMALINK], ["Close"]]);
		expect(ask).not.toHaveBeenCalled();
	});
});

// The target: what each kind of plane shows in a strip pane, every action
// handed. A system plane hands no delete, as its pane does; it keeps
// Rename... and Change icon..., which the server allows it.
const KINDS: Record<string, [Partial<PlaneMenuProps>, string[][]]> = {
	web: [{}, TABLE.strip],
	inspector: [
		{ viewer: "inspector" },
		[INFO, LINKS, ["Move to tray", ...ELSEWHERE], ["Close"], ["Add plane inside"], DELETE],
	],
	system: [
		{ remove: null },
		[
			INFO,
			["(run)"],
			LINKS,
			["Move to tray", ...ELSEWHERE],
			["Close"],
			PLANE,
			["Restart plane"],
			VIEW,
		],
	],
	"system inspector": [
		{ viewer: "inspector", remove: null },
		[INFO, LINKS, ["Move to tray", ...ELSEWHERE], ["Close"], ["Add plane inside"]],
	],
};

describe("the plane menu, plane by plane", () => {
	it.each(Object.keys(KINDS))("%s: its groups and rows, in order", (kind) => {
		const [more, want] = KINDS[kind];
		draw({ ...all("strip"), ...more });
		expect(groups()).toEqual(want);
	});

	it("gives the web viewer's planes every viewer row, the inspector's none", () => {
		expect(VIEWER_ROWS.web).toEqual(["edit", "run", "view"]);
		expect(VIEWER_ROWS.inspector).toEqual([]);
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

	it("asks for the plane's info as it opens, on a pane and on a tree row alike", () => {
		draw(all("strip"));
		expect(ask).toHaveBeenCalledTimes(1);
		act(() => root.render(null));
		draw(all("sidebar"));
		expect(ask).toHaveBeenCalledTimes(2);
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
