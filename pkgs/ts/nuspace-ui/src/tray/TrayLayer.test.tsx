// The tray in a window, against the played server (../testing/space.ts): what
// is open with it, how a Cell gets in and out of it, where a link goes, and
// what drops on it. Where softstone puts the windows is checked in a real browser.

import { History } from "@nustackdev/nu-ui";
import { TooltipProvider } from "@softstone/ui";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import "../cell/Cell";
import { addPage, closeAddPage } from "../core/addPage";
import { knownDesks } from "../core/desks";
import { currentRoute, linksOf, resetRouter } from "../core/router";
import { type Desk, type Link, register } from "../core/wire";
import { NO_HOME_IN_TRAY, NO_STRIP_IN_TRAY } from "../desk/dnd";
import { shownLinks } from "../desk/model";
import { Shell } from "../shell/Shell";
import { openSpace, page, plain, type Space } from "../testing/space";
import { closeTrayWindow, getTrays, openTrayWindow, setTrayStack, trayLink } from "./store";
import { MOVE_HERE, REPLACE } from "./TrayLayer";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
globalThis.ResizeObserver ??= class {
	observe() {}
	unobserve() {}
	disconnect() {}
} as unknown as typeof ResizeObserver;
Element.prototype.scrollIntoView ??= () => {};

// A Page draws links to some Cells.
register("PageRun", {
	component: ({ path }) => (
		<div data-testid="page">
			{path.join("/")}
			{["growth", "release", "plan", "team"].map((id) => (
				<a key={id} href={`/id/${id}?by=link`}>
					{id}
				</a>
			))}
		</div>
	),
});

const pane = (cell: string) => ({
	panes: [{ share: 1, original: { cell, params: { of: "desk" } } }],
});
const WORK: Desk = {
	name: "Work",
	items: [{ id: "s", kind: "strip", columns: [pane("plan"), pane("release"), pane("team")] }],
};
const onDesk = () =>
	knownDesks()
		?.work.items.flatMap(shownLinks)
		.map((link) => link.cell);

let host: HTMLDivElement;
let root: Root;
let space: Space;

const settle = () => {
	for (let said = -1; said !== space.heard.length; ) {
		said = space.heard.length;
		act(() => space.answer());
	}
};
const put = (cell: string, params = {}) => {
	act(() => openTrayWindow({ cell, params }));
	settle();
};
const go = (address: string) => {
	act(() => void History.push(address));
	settle();
};
const click = (el: Element | null | undefined) => {
	act(() => (el as HTMLElement).click());
	settle();
};

const win = (cell: string) =>
	document.querySelector(`[data-slot="tray"][data-tray-id="${cell}"]`) as HTMLElement;
const bar = () => document.querySelector('[data-slot="tray-bar"]') as HTMLElement;
const item = (cell: string) =>
	document.querySelector(`[data-tray-item="${cell}"] [data-slot="tray-item-button"]`);
const names = () =>
	[...bar().querySelectorAll('[data-slot="tray-title"]')].map((el) => el.textContent);
const stage = () => host.querySelector("main") as HTMLElement;
const onIt = () => linksOf(currentRoute()).map((link) => link.cell);
const linkIn = (at: HTMLElement, cell: string) => at.querySelector(`a[href^="/id/${cell}?"]`);
const lists = () =>
	space.heard
		.filter((ev) => ev.event === "viewers.open")
		.map((ev) => (ev.cells as Link[]).map((link) => link.cell));
const menuOf = (el: Element | null | undefined) => {
	act(() => {
		el?.dispatchEvent(new MouseEvent("contextmenu", { bubbles: true, cancelable: true }));
	});
	return [...document.querySelectorAll<HTMLElement>('[role="menuitem"]')];
};
const labels = (rows: HTMLElement[]) =>
	rows.map((row) => row.firstElementChild?.nextSibling?.textContent);
const pick = (el: Element | null | undefined, label: string) =>
	click(menuOf(el).find((row) => row.textContent?.includes(label)));

beforeEach(() => {
	window.history.replaceState(null, "", "/id/plan");
	resetRouter();
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
	act(() => {
		space = openSpace({
			cells: [page("growth"), page("release", "growth"), page("plan"), plain("team")],
			desks: { work: WORK },
		});
	});
	act(() =>
		root.render(
			<TooltipProvider>
				<Shell />
			</TooltipProvider>,
		),
	);
	settle();
});

afterEach(() => {
	for (const cell of getTrays().order) act(() => closeTrayWindow(cell));
	act(() => setTrayStack({ ...getTrays(), mode: "bottom" }));
	act(() => root.unmount());
	act(() => space.close());
	host.remove();
});

describe("what is open", () => {
	it("is the stage and the open windows, without the minimized ones", () => {
		put("release", { team: "a" });
		expect(space.heard.at(-1)).toMatchObject({
			event: "viewers.open",
			cells: [
				{ cell: "plan", params: {} },
				{ cell: "release", params: { team: "a" } },
			],
		});
		expect(win("release").querySelector('[data-testid="page"]')?.textContent).toContain(
			space.at("release")?.join("/"),
		);
		// A window has no header of a Viewer.
		expect(win("release").querySelector("header")).toBeNull();
		put("team");
		expect(win("team").querySelector("h1")?.textContent).toBe("team");
		expect(lists().at(-1)).toEqual(["plan", "release", "team"]);
		click(item("release"));
		expect(lists().at(-1)).toEqual(["plan", "team"]);
		expect(names()).toContain("release");
		expect(win("release").querySelector("section")).toBeNull();
	});

	it("is not said again when a cell only goes elsewhere", () => {
		put("growth");
		const run = space.at("growth");
		const said = lists().length;
		// `plan` is on the stage and `growth` is home: they swap.
		pick(stage().querySelector("header"), "Open in tray");
		expect(onIt()).toEqual(["growth"]);
		expect(getTrays().order).toEqual(["plan"]);
		expect(lists()).toHaveLength(said);
		expect(space.at("growth")).toEqual(run);
	});

	it("says it of a cell that isn't in the space, which can be closed", () => {
		put("release");
		act(() => space.detach("release"));
		expect(names()).toEqual(["release"]);
		expect(win("release").textContent).toContain("Nothing is at this address");
		expect(document.querySelector('[data-slot="tray-menu"]')).toBeNull();
		click(win("release").querySelector("section button"));
		expect(getTrays().order).toEqual([]);
	});

	it("names a minimized one that no list has, as it was last", () => {
		put("release");
		click(item("release"));
		act(() => root.unmount());
		act(() => space.close());
		act(() => {
			space = openSpace({
				cells: [page("growth"), page("release", "growth"), page("plan"), plain("team")],
			});
		});
		root = createRoot(host);
		act(() =>
			root.render(
				<TooltipProvider>
					<Shell />
				</TooltipProvider>,
			),
		);
		settle();
		expect(names()).toEqual(["release"]);
	});
});

describe("one place for a cell", () => {
	it("leaves the tray as the stage comes to show it, by Back too", async () => {
		go("/id/release?q=1");
		pick(stage().querySelector("header"), "Open in tray");
		expect(trayLink("release").params).toEqual({ q: "1" });
		expect(onIt()).toEqual(["growth"]);
		await act(async () => {
			const landed = new Promise<void>((done) => {
				const off = History.subscribe(() => {
					off();
					done();
				});
			});
			window.history.back();
			await landed;
		});
		settle();
		expect(onIt()).toEqual(["release"]);
		expect(getTrays().order).toEqual([]);
	});

	it("stays while the stage shows the one above it", () => {
		put("release");
		go("/id/growth");
		expect(getTrays()).toMatchObject({ order: ["release"], open: ["release"] });
	});

	it("goes to the stage with its params, by its menu and by its row", () => {
		for (const way of ["menu", "row"]) {
			go("/id/plan");
			put("release", { q: "1" });
			const menu = document.querySelector('[data-slot="tray-menu"]')?.closest("[data-tray-item]");
			expect(labels(menuOf(menu))).toEqual([
				"Open in full",
				"Open to the side",
				"Open in a new desk",
				"Copy link",
				"Add page inside",
				"Restart",
			]);
			if (way === "menu") pick(menu, "Open in full");
			else click(host.querySelector('aside a[href="/id/release"]'));
			expect(linksOf(currentRoute())).toEqual([{ cell: "release", params: { q: "1" } }]);
			expect(getTrays().order).toEqual([]);
		}
	});

	it("leaves a desk for the tray and goes back beside its panes, as it is", () => {
		go("/d/work/s");
		const said = lists().length;
		pick(stage().querySelector('[data-viewer="release"] header'), "Open in tray");
		expect(onDesk()).toEqual(["plan", "team"]);
		expect(trayLink("release").params).toEqual({ of: "desk" });
		const menu = () => document.querySelector('[data-tray-item="release"]');
		pick(menu(), "Open to the side");
		expect(onDesk()).toEqual(["plan", "release", "team"]);
		expect(getTrays().order).toEqual([]);
		pick(stage().querySelector('[data-viewer="release"] header'), "Open in tray");
		pick(menu(), "Open in a new desk");
		expect(onIt()).toEqual(["release"]);
		expect(onDesk()).toEqual(["plan", "team"]);
		expect(getTrays().order).toEqual([]);
		expect(lists()).toHaveLength(said + 1);
	});

	it("keeps home on the stage, as there is nowhere to go", () => {
		go("/id/growth");
		expect(labels(menuOf(stage().querySelector("header")))).not.toContain("Open in tray");
	});
});

describe("a page added inside", () => {
	const add = (el: Element | null | undefined, parent: string) => {
		pick(el, "Add page inside");
		act(() => {
			closeAddPage();
			addPage("nuspace.page", parent);
		});
		settle();
		return space.cells.at(-1)?.id as string;
	};

	it("shows in the window that it was asked from, and off a row on the stage", () => {
		put("release");
		const made = add(document.querySelector('[data-tray-item="release"]'), "release");
		expect(getTrays().order).toEqual([made]);
		expect(onIt()).toEqual(["plan"]);
		const other = add(host.querySelector('aside a[href="/id/growth"]'), "growth");
		expect(onIt()).toEqual([other]);
		expect(getTrays().order).toEqual([made]);
	});

	it("shows in the pane that it was asked from", () => {
		go("/d/work/s");
		const made = add(stage().querySelector('[data-viewer="release"] header'), "release");
		expect(onIt()).toEqual(["plan", made, "team"]);
	});
});

describe("a link", () => {
	it("in a window shows its cell there, and one on the stage moves the stage", () => {
		put("release");
		click(linkIn(win("release"), "release"));
		expect(trayLink("release").params).toEqual({ by: "link" });
		click(linkIn(win("release"), "team"));
		expect(getTrays()).toMatchObject({ order: ["team"], params: { team: { by: "link" } } });
		expect(onIt()).toEqual(["plan"]);
		click(linkIn(stage(), "growth"));
		expect(onIt()).toEqual(["growth"]);
	});

	it("by a path in a window opens there, once it is known", () => {
		put("release");
		const link = linkIn(win("release"), "team") as HTMLAnchorElement;
		link.href = "/c/team";
		click(link);
		expect(getTrays().order).toEqual(["team"]);
		expect(onIt()).toEqual(["plan"]);
	});

	it("goes to a cell where it is on the screen already", () => {
		put("release");
		put("growth");
		click(item("release"));
		click(linkIn(stage(), "release"));
		expect(onIt()).toEqual(["plan"]);
		expect(getTrays()).toMatchObject({ order: ["release", "growth"], front: "release" });
		expect(getTrays().open).toContain("release");
		expect(trayLink("release").params).toEqual({});
		click(linkIn(win("growth"), "plan"));
		expect(onIt()).toEqual(["plan"]);
		expect(getTrays().order).toEqual(["release", "growth"]);
	});
});

describe("drag and drop", () => {
	const data: Record<string, string> = {};
	let effect = "";
	const fire = (el: Element | null | undefined, type: string, x = 0, y = 0) => {
		const event = new Event(type, { bubbles: true, cancelable: true });
		const dataTransfer = {
			get types() {
				return Object.keys(data);
			},
			setData: (mime: string, text: string) => {
				data[mime] = text;
			},
			set dropEffect(to: string) {
				effect = to;
			},
			getData: (mime: string) => data[mime] ?? "",
		};
		Object.assign(event, { dataTransfer, clientX: x, clientY: y });
		act(() => {
			el?.dispatchEvent(event);
		});
		return event.defaultPrevented;
	};
	const label = (at: HTMLElement) => at.querySelector('[data-slot="tray-drop-label"]')?.textContent;
	const row = (cell: string) =>
		host.querySelector(`aside a[href="/id/${cell}"]`)?.closest("[role=treeitem]");

	beforeEach(() => {
		for (const mime of Object.keys(data)) delete data[mime];
	});
	afterEach(() => void fire(document.body, "dragend"));
	const carried = () => JSON.parse(data["application/x-nuspace-link"]);

	it("opens a row that drops on the bar, which shows for it when it is empty", () => {
		expect(bar().dataset.state).toBe("closed");
		fire(row("team"), "dragstart");
		fire(document.body, "dragenter");
		expect(bar().dataset.state).toBe("open");
		expect(fire(bar(), "dragover")).toBe(true);
		expect(label(bar())).toBe("Open in tray");
		fire(bar(), "drop");
		settle();
		expect(getTrays().order).toEqual(["team"]);
		expect(lists().at(-1)).toEqual(["plan", "team"]);
	});

	it("takes what the stage shows by its header, but not home", () => {
		go("/id/release?q=1");
		fire(stage().querySelector("header"), "dragstart");
		expect(carried()).toEqual({ kind: "link", link: { cell: "release", params: { q: "1" } } });
		fire(bar(), "dragover");
		fire(bar(), "drop");
		settle();
		expect(trayLink("release").params).toEqual({ q: "1" });
		expect(onIt()).toEqual(["growth"]);
		fire(stage().querySelector("header"), "dragstart");
		fire(bar(), "dragover");
		expect(label(bar())).toBe(NO_HOME_IN_TRAY);
		expect(effect).toBe("none");
	});

	it("puts another cell in a window, away from where it was", () => {
		put("release");
		put("team", { q: "1" });
		fire(item("team"), "dragstart");
		expect(carried()).toEqual({ kind: "link", link: { cell: "team", params: { q: "1" } } });
		expect(fire(win("release"), "dragover")).toBe(true);
		expect(label(win("release"))).toBe(REPLACE);
		fire(win("release"), "drop");
		expect(getTrays()).toMatchObject({ order: ["team"], params: { team: { q: "1" } } });
		// On its own, or on the bar while it is open, it changes nothing.
		fire(row("team"), "dragstart");
		expect(fire(win("team"), "dragover")).toBe(false);
		expect(fire(bar(), "dragover")).toBe(false);
		click(item("team"));
		expect(fire(bar(), "dragover")).toBe(true);
	});

	it("moves a window along the bar, among those that are open or minimized as it is", () => {
		for (const cell of ["growth", "release", "team"]) put(cell);
		click(item("growth"));
		// growth is minimized and comes first, then release and team.
		const at = { growth: 0, release: 100, team: 200 };
		for (const [cell, left] of Object.entries(at)) {
			const el = item(cell)?.parentElement as HTMLElement;
			el.getBoundingClientRect = () => new DOMRect(left, 0, 100, 28);
		}
		const spot = () => host.querySelector<HTMLElement>("[data-tray-spot]");
		fire(item("team"), "dragstart");
		fire(bar(), "dragover", 260);
		expect(spot()).toBeNull();
		fire(bar(), "dragover", 20);
		expect(spot()?.style.left).toBe("98px");
		expect(label(bar())).toBe(MOVE_HERE);
		fire(bar(), "drop", 20);
		expect(spot()).toBeNull();
		expect(getTrays().order).toEqual(["growth", "team", "release"]);
		// Dropped where it is, nothing opens.
		fire(item("growth"), "dragstart");
		expect(fire(bar(), "dragover", 20)).toBe(false);
		fire(bar(), "drop", 20);
		expect(getTrays()).toMatchObject({ order: ["growth", "team", "release"] });
		expect(getTrays().open).not.toContain("growth");
	});

	it("takes a pane off its desk, but no whole strip", () => {
		go("/d/work/s");
		fire(stage().querySelector('[data-viewer="release"] header'), "dragstart");
		expect(fire(bar(), "dragover")).toBe(true);
		fire(bar(), "drop");
		expect(getTrays().order).toEqual(["release"]);
		expect(onDesk()).toEqual(["plan", "team"]);
		fire(document.body, "dragend");
		for (const mime of Object.keys(data)) delete data[mime];
		fire(host.querySelector('aside a[href="/d/work/s"]')?.closest("[role=treeitem]"), "dragstart");
		fire(win("release"), "dragover");
		expect(label(win("release"))).toBe(NO_STRIP_IN_TRAY);
		expect(effect).toBe("none");
	});

	it("takes nothing but a cell", () => {
		data["text/plain"] = "hi";
		expect(fire(bar(), "dragover")).toBe(false);
	});
});
