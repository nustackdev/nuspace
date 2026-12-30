// The tray in a window, against the played server (../testing/space.ts): what
// is open with it, how a Cell gets in and out of it, and where a link goes.
// Where the kit puts the windows is checked in a real browser.

import { History, TooltipProvider } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import "../cell/Cell";
import { knownDesks } from "../core/desks";
import { currentRoute, linksOf, resetRouter } from "../core/router";
import { type Desk, type Link, register } from "../core/wire";
import { shownLinks } from "../desk/model";
import { Shell } from "../shell/Shell";
import { openSpace, page, plain, type Space } from "../testing/space";
import { closeTrayWindow, getTrays, openTrayWindow, setTrayStack, trayLink } from "./store";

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
				<a key={id} href={`/c/@${id}?by=link`}>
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
const linkIn = (at: HTMLElement, cell: string) => at.querySelector(`a[href^="/c/@${cell}?"]`);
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
	window.history.replaceState(null, "", "/c/@plan");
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
		go("/c/@release?q=1");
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
		go("/c/@growth");
		expect(getTrays()).toMatchObject({ order: ["release"], open: ["release"] });
	});

	it("goes to the stage with its params, by its menu and by its row", () => {
		for (const way of ["menu", "row"]) {
			go("/c/@plan");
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
			else click(host.querySelector('aside a[href="/c/@release"]'));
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
		go("/c/@growth");
		expect(labels(menuOf(stage().querySelector("header")))).not.toContain("Open in tray");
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
