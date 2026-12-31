// The window, from the first frame to a Page that fails, against the played
// server (../testing/space.ts). What the keys and the menus do is here; what
// CSS and the layout do is checked in a real browser.

import { History } from "@nustackdev/nu-ui";
import { ROVING_KEY, TooltipProvider } from "@softstone/ui";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import "../cell/Cell";
import { closeAddPage, openAddPage } from "../core/addPage";
import { resetRouter } from "../core/router";
import { register } from "../core/wire";
import {
	block,
	openSpace,
	page,
	plain,
	RECIPES,
	type Space,
	type SpaceOptions,
	STEP,
} from "../testing/space";
import { closeTrayWindow, getTrays, openTrayWindow } from "../tray/store";
import { Shell } from "./Shell";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

globalThis.ResizeObserver ??= class {
	observe() {}
	unobserve() {}
	disconnect() {}
} as unknown as typeof ResizeObserver;
Element.prototype.scrollIntoView ??= () => {};

// What the Page draws is not what is tested here.
register("PageRun", { component: ({ path }) => <div data-testid="page">{path.join("/")}</div> });

let host: HTMLDivElement;
let root: Root;
let space: Space;

const CELLS = [
	page("growth"),
	page("release", "growth"),
	page("notes", "release"),
	page("plan"),
	block("goals", "growth"),
];

function open(options: SpaceOptions = { cells: CELLS }) {
	act(() => {
		space = openSpace(options);
	});
	act(() =>
		root.render(
			<TooltipProvider>
				<Shell />
			</TooltipProvider>,
		),
	);
	settle();
}

/** The server takes what it heard. */
const answer = () => act(() => space.answer());
/** Until nothing is left to answer: an answer can make the browser ask for more. */
const settle = () => {
	for (let said = -1; said !== space.heard.length; ) {
		said = space.heard.length;
		answer();
	}
};
/** The lists of what is open that it heard, the Cells alone. */
const lists = () =>
	space.heard
		.filter((ev) => ev.event === "viewers.open")
		.map((ev) => (ev.cells as { cell: string }[]).map((link) => link.cell));
const go = (address: string) => {
	act(() => void History.push(address));
	settle();
};
/** Back, which the browser does later. */
const back = async () => {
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
};

const sidebar = () => host.querySelector<HTMLElement>("aside") as HTMLElement;
const stage = () => host.querySelector<HTMLElement>("main") as HTMLElement;
const tree = () => sidebar().querySelector<HTMLElement>('[role="tree"][aria-label="Space"]');
const rows = () =>
	[...(tree()?.querySelectorAll<HTMLElement>("[aria-level]") ?? [])].map(
		(r) => `${"  ".repeat(Number(r.getAttribute("aria-level")) - 1)}${r.getAttribute(ROVING_KEY)}`,
	);
const row = (id: string) =>
	sidebar().querySelector<HTMLElement>(`[${ROVING_KEY}="${id}"]`) as HTMLElement;
const selected = () =>
	sidebar().querySelector<HTMLElement>('[aria-selected="true"]')?.getAttribute(ROVING_KEY) ?? null;
const dot = (at: HTMLElement) => at.querySelector<HTMLElement>('[data-slot="status-dot"]');
const button = (at: HTMLElement, label: string) =>
	at.querySelector<HTMLElement>(`button[aria-label="${label}"]`) as HTMLElement;
const named = (at: ParentNode, selector: string, text: string) =>
	[...at.querySelectorAll<HTMLElement>(selector)].find((el) =>
		el.textContent?.includes(text),
	) as HTMLElement;
const click = (el: HTMLElement) => act(() => el.click());
const press = (el: EventTarget, key: string, more: KeyboardEventInit = {}) =>
	act(() => {
		el.dispatchEvent(
			new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true, ...more }),
		);
	});

beforeEach(() => {
	window.history.replaceState(null, "", "/");
	resetRouter();
	window.localStorage.clear();
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
});

afterEach(() => {
	act(() => closeAddPage());
	act(() => root.unmount());
	act(() => space.close());
	host.remove();
});

describe("the stage", () => {
	it("holds a skeleton until the page has drawn, then the page under its trail", () => {
		open({ booting: true });
		expect(stage().querySelector("[data-page-skeleton]")).not.toBeNull();
		expect(sidebar().querySelector('[aria-busy="true"]')).not.toBeNull();
		act(() => space.close());

		window.history.replaceState(null, "", "/c/growth/release/notes");
		const [growth, release, notes] = CELLS;
		open({ cells: [growth, release, { ...notes, starting: true }] });
		expect(stage().querySelector("[data-page-skeleton]")).not.toBeNull();
		expect(stage().querySelector("header")?.textContent).toBe("growthreleasenotes");
		act(() => space.run("notes", "going"));
		expect(stage().querySelector("[data-page-skeleton]")).toBeNull();
		expect(stage().querySelector('[data-testid="page"]')?.textContent).toBe(
			space.at("notes")?.join("/"),
		);
		expect(document.title).toBe("notes");
	});

	it("says why a page failed, and runs it again", () => {
		open();
		act(() => space.run("growth", "failed", "boom"));
		expect(stage().querySelector('[role="alert"]')?.textContent).toContain("boom");
		click(named(stage(), "button", "Restart"));
		expect(space.heard.at(-1)).toMatchObject({ event: "page.restart", page: "growth" });
		answer();
		expect(stage().querySelector('[data-testid="page"]')).not.toBeNull();
	});

	it("says so when an address leads nowhere, with a way home", () => {
		window.history.replaceState(null, "", "/c/nowhere");
		open();
		expect(stage().textContent).toContain("Nothing is at this address");
		expect(stage().querySelector("header")).toBeNull();
		expect(document.title).toBe("nuspace");
		click(named(stage(), "a", "Go home"));
		settle();
		expect(selected()).toBe("growth");
	});
});

describe("what is open", () => {
	const rowLink = (id: string) => row(id).querySelector("a") as HTMLElement;

	it("follows a click at once, and says each list once", () => {
		open();
		expect(lists()).toEqual([["growth"]]);
		// Two quick ones, before the server says anything.
		click(rowLink("plan"));
		expect(selected()).toBe("plan");
		expect(stage().querySelector("header")?.textContent).toBe("plan");
		expect(stage().querySelector("[data-page-skeleton]")).not.toBeNull();
		click(rowLink("growth"));
		click(rowLink("plan"));
		settle();
		expect(lists().slice(1)).toEqual([["plan"], ["growth"], ["plan"]]);
		expect(space.at("growth")).toBeNull();
		expect(stage().querySelector('[data-testid="page"]')).not.toBeNull();
		expect(window.location.pathname).toBe("/c/plan");
		// Spelling the address opens nothing.
		expect(lists()).toHaveLength(4);
	});

	it("says nothing until it knows, and all of it to a server that comes back", () => {
		window.history.replaceState(null, "", "/c/growth/release?team=a");
		open({ cells: CELLS, booting: true });
		expect(space.heard).toEqual([]);
		act(() => space.close());
		open();
		expect(space.heard.map((ev) => ev.event)).toEqual(["address.find", "viewers.open"]);
		expect(space.heard[1].cells).toEqual([{ cell: "release", params: { team: "a" } }]);
		const before = window.history.length;
		act(() => space.close());
		open();
		// It knows the Cell by now.
		expect(space.heard.map((ev) => ev.event)).toEqual(["viewers.open"]);
		expect(window.history.length).toBe(before);
	});

	it("asks a server that comes back again for what led nowhere", () => {
		window.history.replaceState(null, "", "/c/late");
		open();
		expect(stage().textContent).toContain("Nothing is at this address");
		act(() => space.close());
		open({ cells: [...CELLS, page("late")] });
		expect(selected()).toBe("late");
	});

	it("comes back by Back, and is at the first page at /, also from one that is gone", async () => {
		open();
		go("/id/plan?team=a");
		expect(window.location.search).toBe("?team=a");
		await back();
		expect(selected()).toBe("growth");
		expect(window.location.pathname).toBe("/c/growth");
		go("/id/plan?team=a");
		expect(History.current().url).toBe("/c/plan?team=a");
		go("/");
		expect(History.current().url).toBe("/c/growth");
		expect(lists().at(-1)).toEqual(["growth"]);
		go("/id/plan");
		act(() => space.detach("plan"));
		expect(stage().textContent).toContain("Nothing is at this address");
		expect(document.title).toBe("nuspace");
		settle();
		click(named(stage(), "a", "Go home"));
		settle();
		expect(selected()).toBe("growth");
	});

	it("has the address follow a rename, and nothing is at the old one", () => {
		open();
		act(() => space.look("growth", { name: "plans" }));
		expect(window.location.pathname).toBe("/c/plans");
		go("/c/growth");
		expect(stage().textContent).toContain("Nothing is at this address");
		go("/c/plans/");
		expect(selected()).toBe("growth");
		expect(window.location.pathname).toBe("/c/plans");
	});

	it("shows one again that comes back to the space", () => {
		open();
		go("/id/plan");
		act(() => space.detach("plan"));
		settle();
		expect(stage().querySelector('[data-testid="page"]')).toBeNull();
		act(() => space.add(page("plan")));
		expect(stage().querySelector('[data-testid="page"]')).not.toBeNull();
		expect(document.title).toBe("plan");
	});
});

describe("a cell that is no page", () => {
	const team = [plain("team"), plain("job", "team", { cls: ["nightly"], spec: "space.job" })];

	it("shows as it is, with a way to those above and in it", () => {
		window.history.replaceState(null, "", "/c/team/job");
		open({ cells: [...CELLS, ...team, page("report", "job")] });
		expect(stage().querySelector("h1")?.textContent).toBe("job");
		expect(stage().querySelector("header")?.textContent).toBe("teamjob");
		expect(stage().textContent).toContain("nightly");
		expect(stage().textContent).toContain("space.job 1");
		expect(stage().textContent).toContain("Never ran");
		act(() => space.ran("job", { state: "failed", ended: 2, error: "boom" }));
		expect(stage().querySelector('[role="alert"]')?.textContent).toContain("boom");
		expect(selected()).toBe("job");
		click(named(stage().querySelector('[aria-label="Children"]') as HTMLElement, "a", "report"));
		settle();
		expect(stage().querySelector('[data-testid="page"]')).not.toBeNull();
		click(named(stage(), "header a", "job"));
		settle();
		expect(stage().querySelector("h1")?.textContent).toBe("job");
	});

	it("becomes a page and stops being one in its place", () => {
		window.history.replaceState(null, "", "/c/team/job");
		open({ cells: [...CELLS, ...team] });
		act(() => space.classify("job", ["page"]));
		expect(stage().querySelector('[data-testid="page"]')).not.toBeNull();
		expect(stage().querySelector("h1")).toBeNull();
		act(() => space.classify("job", []));
		expect(stage().querySelector('[data-testid="page"]')).toBeNull();
		expect(stage().querySelector("h1")?.textContent).toBe("job");
		expect(window.location.pathname).toBe("/c/team/job");
	});
});

describe("the sidebar", () => {
	it("opens a page by its row, with the ones above it unfolded", () => {
		open();
		expect(rows()).toEqual(["growth", "plan"]);
		expect(selected()).toBe("growth");
		click(row("plan").querySelector("a") as HTMLElement);
		expect(window.location.pathname).toBe("/id/plan");
		settle();
		expect(selected()).toBe("plan");
		expect(document.title).toBe("plan");

		go("/id/notes");
		expect(rows()).toEqual(["growth", "  release", "    notes", "  goals", "plan"]);
		expect(selected()).toBe("notes");
		const rail = host.querySelectorAll("aside")[1];
		expect(rail.querySelector('[aria-current="page"]')?.getAttribute("href")).toBe("/id/growth");
	});

	it("does not move for the row of the page it is on", () => {
		open();
		const before = window.history.length;
		click(row("growth").querySelector("a") as HTMLElement);
		expect(window.history.length).toBe(before);
		expect(window.location.pathname).toBe("/c/growth");
	});

	it("shows a fold at once, and keeps the last click over the answer to an earlier one", () => {
		open();
		click(button(row("growth"), "Expand"));
		expect(row("growth").getAttribute("aria-expanded")).toBe("true");
		// Folded again before the first answer.
		click(button(row("growth"), "Collapse"));
		const [first, second] = space.heard.slice(-2);
		expect([first.open, second.open]).toEqual([true, false]);
		// Only the first is answered: as if the second was still on its way.
		act(() => space.add(page("extra")));
		expect(row("growth").getAttribute("aria-expanded")).toBe("false");
		answer();
		expect(rows()).toEqual(["growth", "plan", "extra"]);
	});

	it("shows every cell with a plus and its menu", () => {
		const table = { ...RECIPES[1], id: "nuspace.table", icon: "lucide:table" };
		const cells = [
			...CELLS,
			block("numbers", "growth", { spec: "nuspace.table" }),
			plain("team"),
			plain("job", "team", { spec: "space.job" }),
		];
		open({ cells, recipes: [...RECIPES, table], unfolded: ["growth", "team"] });
		expect(rows()).toEqual([
			"growth",
			"  release",
			"  goals",
			"  numbers",
			"plan",
			"team",
			"  job",
		]);
		const buttons = (id: string) =>
			[...row(id).querySelectorAll("button")].map((b) => b.getAttribute("aria-label"));
		expect(buttons("growth")).toEqual(["Collapse", "Add page in growth", "Actions for growth"]);
		expect(buttons("plan")).toEqual(["Add page in plan", "Actions for plan"]);
		expect(buttons("team")).toEqual(["Collapse", "Add page in team", "Actions for team"]);
		expect(buttons("job")).toEqual(["Add page in job", "Actions for job"]);
		expect(row("growth").querySelector('[data-kind="gricon"]')).not.toBeNull();
		const icon = (id: string) =>
			row(id).querySelector('[data-kind="lucide"]')?.getAttribute("class");
		expect(icon("team")).toContain("folder");
		expect(icon("job")).toContain("box");
		expect(icon("numbers")).toContain("table");
		click(button(sidebar(), "Collapse all"));
		answer();
		expect(rows()).toEqual(["growth", "plan", "team"]);
	});

	it("has the next children of a cell show when asked, by its last row", () => {
		const many = Array.from({ length: 2 * STEP }, (_, i) => plain(`c${i}`, "team"));
		open({ cells: [page("growth"), plain("team"), ...many, page("plan")], unfolded: ["team"] });
		expect(rows().slice(-3)).toEqual([`  c${STEP - 1}`, "  +more/team", "plan"]);
		expect(row("c0").getAttribute("aria-setsize")).toBe("-1");
		press(row("+more/team"), "Enter");
		expect(space.heard.at(-1)).toMatchObject({ event: "cell.more", cell: "team" });
		answer();
		expect(rows()).toHaveLength(2 * STEP + 3);
		expect(row("+more/team")).toBeNull();
	});

	it("drags a cell into another, and says why a drop is refused", () => {
		open();
		click(button(row("growth"), "Expand"));
		answer();
		const carried = new Map<string, string>();
		const dataTransfer = {
			types: [],
			setData: (type: string, data: string) => carried.set(type, data),
		};
		const drag = (type: string, id: string) => {
			const e = new Event(type, { bubbles: true, cancelable: true });
			// Nothing is laid out here, so every place on a row is its middle.
			Object.assign(e, { dataTransfer, clientX: 0, clientY: 0 });
			act(() => {
				row(id).dispatchEvent(e);
			});
			return e.defaultPrevented;
		};
		const hint = () => tree()?.querySelector("[data-drop-hint]")?.textContent;

		// A Block goes anywhere too.
		drag("dragstart", "goals");
		expect(drag("dragover", "release")).toBe(true);
		expect(hint()).toBe("Move inside");
		drag("dragend", "goals");
		carried.clear();
		expect(row("growth").draggable).toBe(true);
		drag("dragstart", "growth");
		expect([...carried]).toEqual([
			["application/x-nuspace-link", '{"kind":"link","link":{"cell":"growth","params":{}}}'],
		]);
		expect(drag("dragover", "release")).toBe(false);
		expect(hint()).toBe("Can't move into itself");
		drag("dragend", "growth");
		expect(hint()).toBeUndefined();

		drag("dragstart", "plan");
		expect(drag("dragover", "goals")).toBe(true);
		expect(hint()).toBe("Move inside");
		expect(drag("dragover", "release")).toBe(true);
		expect(hint()).toBe("Move inside");
		drag("drop", "release");
		expect(space.heard.slice(-2)).toMatchObject([
			{ event: "cell.move", cell: "plan", into: "release", before: "" },
			{ event: "cell.fold", cell: "release", open: true },
		]);
		answer();
		expect(rows()).toEqual(["growth", "  release", "    notes", "    plan", "  goals"]);
	});

	it("takes a cell from wherever it is dragged, and leaves it there on the screen", () => {
		const pane = (cell: string) => ({ panes: [{ share: 1, original: { cell, params: {} } }] });
		open({
			cells: CELLS,
			desks: {
				work: { name: "Work", items: [{ id: "s", kind: "strip", columns: [pane("plan")] }] },
			},
		});
		act(() => openTrayWindow({ cell: "plan", params: {} }));
		answer();
		const at = window.location.pathname;
		const onto = (el: Element | null | undefined, type: string) => {
			const e = new Event(type, { bubbles: true, cancelable: true });
			Object.assign(e, { dataTransfer: { types: [], setData() {} }, clientX: 0, clientY: 0 });
			act(() => void el?.dispatchEvent(e));
			return e.defaultPrevented;
		};
		const hint = () => tree()?.querySelector("[data-drop-hint]")?.textContent;
		const strip = sidebar().querySelector('a[href="/d/work/s"]')?.closest("[role=treeitem]");

		onto(strip, "dragstart");
		expect(onto(row("growth"), "dragover")).toBe(false);
		expect(hint()).toBe("Can't move a strip in here");
		onto(strip, "dragend");
		for (const from of [
			() => sidebar().querySelector('[data-opens-pane="plan"]')?.closest("[role=treeitem]"),
			() => document.querySelector('[data-tray-item="plan"] [data-slot=tray-item-button]'),
		]) {
			onto(from(), "dragstart");
			expect(onto(row("growth"), "dragover")).toBe(true);
			expect(hint()).toBe("Move inside");
			onto(document.body, "dragend");
			expect(hint()).toBeUndefined();
		}
		// Home by its header, though it can't leave the stage.
		onto(stage().querySelector("header"), "dragstart");
		expect(onto(row("plan"), "dragover")).toBe(true);
		onto(row("plan"), "drop");
		expect(space.heard).toContainEqual(
			expect.objectContaining({ event: "cell.move", cell: "growth", into: "plan", before: "" }),
		);
		answer();
		expect(rows()).toEqual(["plan", "  growth"]);
		expect(window.location.pathname).toBe(at);
		expect(getTrays().order).toEqual(["plan"]);
		act(() => closeTrayWindow("plan"));
	});

	it("says by a dot how the last run of a cell does", () => {
		open();
		expect(dot(row("growth"))).toBeNull();
		act(() => space.ran("growth", { began: 5 }));
		expect(dot(row("growth"))?.dataset.tone).toBe("ok");
		expect(dot(row("growth"))?.getAttribute("aria-label")).toMatch(/^Running since /);
		act(() => space.ran("growth", { state: "failed", began: 5, ended: 6 }));
		expect(dot(row("growth"))?.dataset.tone).toBe("danger");
		expect(dot(row("growth"))?.title).toMatch(/^Failed at /);
		act(() => space.ran("growth", { state: "ok", began: 7, ended: 8 }));
		expect(dot(row("growth"))).toBeNull();
	});

	it("walks its rows with the arrows, one tab stop for all", () => {
		open();
		expect(sidebar().querySelectorAll('[role="treeitem"][tabindex="0"]')).toHaveLength(1);
		act(() => row("growth").focus());
		press(row("growth"), "ArrowRight");
		answer();
		press(row("growth"), "ArrowRight");
		expect(document.activeElement).toBe(row("release"));
		press(row("release"), "ArrowDown");
		expect(document.activeElement).toBe(row("goals"));
		press(row("goals"), "ArrowDown");
		expect(document.activeElement).toBe(row("plan"));
		// Nothing is in it, so there is nothing to unfold.
		press(row("plan"), "ArrowRight");
		expect(rows()).toHaveLength(4);
		press(row("plan"), "ArrowUp");
		press(row("goals"), "ArrowLeft");
		expect(document.activeElement).toBe(row("growth"));
		press(row("growth"), "ArrowLeft");
		expect(rows()).toEqual(["growth", "plan"]);
		press(row("growth"), "ArrowDown");
		press(row("plan"), "Enter");
		expect(window.location.pathname).toBe("/id/plan");
	});
});

describe("adding a page", () => {
	const items = () => [...document.querySelectorAll<HTMLElement>('[role="option"]')];
	const field = () => document.querySelector('[role="combobox"]') as HTMLInputElement;

	it("starts in an empty space, and opens the page once it is there", () => {
		open({ cells: [] });
		click(named(stage(), "button", "Add a page"));
		expect(items().map((i) => i.textContent)).toEqual(["Empty"]);
		click(items()[0]);
		expect(items()).toEqual([]);
		expect(space.heard.at(-1)).toMatchObject({
			event: "page.add",
			recipe: "nuspace.page",
			parent: "root",
		});
		expect(window.location.pathname).toBe("/");
		answer();
		expect(window.location.pathname).toMatch(/^\/id\/new-page-/);
		settle();
		expect(rows()).toHaveLength(1);
		expect(selected()).not.toBeNull();
	});

	it("goes inside the cell of the row that has the keyboard, by the keys", () => {
		open();
		act(() => row("plan").focus());
		press(document.activeElement as HTMLElement, "N", {
			code: "KeyN",
			ctrlKey: true,
			altKey: true,
			shiftKey: true,
		});
		click(items()[0]);
		expect(space.heard.at(-1)).toMatchObject({ event: "page.add", parent: "plan" });
	});

	it("steps through those of all packages with the arrows, and adds with Enter", () => {
		const meme = { ...RECIPES[0], id: "demos.memes", title: "Memes" };
		open({ cells: CELLS, recipes: [meme, ...RECIPES] });
		click(button(row("plan"), "Add page in plan"));
		expect(document.activeElement).toBe(field());
		expect(items().map((i) => i.textContent)).toEqual(["Empty", "Memes"]);
		press(field(), "ArrowDown");
		press(field(), "Enter");
		expect(items()).toEqual([]);
		expect(space.heard.at(-1)).toMatchObject({ recipe: "demos.memes", parent: "plan" });
	});

	it("goes with Escape, and opens anew", () => {
		open();
		click(button(row("plan"), "Add page in plan"));
		press(field(), "Escape");
		expect(items()).toEqual([]);
		expect(space.heard.map((ev) => ev.event)).not.toContain("page.add");
		click(button(row("plan"), "Add page in plan"));
		expect(field().value).toBe("");
		expect(items()).toHaveLength(1);
	});
});

describe("the recipes in the sidebar", () => {
	const both = { ...RECIPES[0], id: "demos.memes", title: "Memes", is_block: true };
	const lines = () =>
		[...sidebar().querySelectorAll<HTMLElement>(`[${ROVING_KEY}^="recipes:"]`)].map(
			(r) => r.textContent,
		);
	const line = (label: string) => named(sidebar(), `[${ROVING_KEY}^="recipes:"]`, label);

	it("are those for pages, by package, folded until one is opened", () => {
		open({ cells: CELLS, recipes: [...RECIPES, both] });
		expect(lines()).toEqual(["nuspace", "demos"]);
		click(line("nuspace"));
		expect(lines()).toEqual(["nuspace", "Empty", "demos"]);
		act(() => line("demos").focus());
		press(line("demos"), "ArrowRight");
		expect(lines()).toEqual(["nuspace", "Empty", "demos", "Memes"]);
		press(line("demos"), "ArrowDown");
		expect(document.activeElement).toBe(line("Memes"));
		press(line("Memes"), "ArrowLeft");
		press(line("demos"), "ArrowLeft");
		expect(lines()).toEqual(["nuspace", "Empty", "demos"]);
	});

	it("are in the order of the menu: nuspace first, the rest as they came, each as it lists its own", () => {
		const of = (id: string, title: string) => ({ ...RECIPES[0], id, title });
		const recipes = [
			of("zoo.zebra", "Zebra"),
			of("zoo.ant", "Ant"),
			...RECIPES,
			of("art.one", "One"),
		];
		open({ cells: CELLS, recipes });
		for (const name of ["zoo", "nuspace", "art"]) click(line(name));
		expect(lines()).toEqual(["nuspace", "Empty", "zoo", "Zebra", "Ant", "art", "One"]);
		click(button(row("plan"), "Add page in plan"));
		const menu = document.querySelector('[role="listbox"]');
		const listed = [...(menu?.querySelectorAll('[role="group"]') ?? [])].map((group) => [
			group.getAttribute("aria-label"),
			...[...group.querySelectorAll('[role="option"]')].map((r) => r.textContent),
		]);
		expect(listed.flat()).toEqual(lines());
	});

	it("make a page at the top and open it, whatever the popup was opened for last", () => {
		open();
		const taken: string[] = [];
		act(() => openAddPage("plan", (id) => taken.push(id)));
		act(() => closeAddPage());
		click(line("nuspace"));
		click(line("Empty"));
		expect(space.heard.at(-1)).toMatchObject({
			event: "page.add",
			recipe: "nuspace.page",
			parent: "root",
		});
		answer();
		expect(window.location.pathname).toMatch(/^\/id\/new-page-/);
		expect(taken).toEqual([]);
	});

	it("have no section when there are none for pages", () => {
		open({ cells: CELLS, recipes: [RECIPES[1]] });
		expect(sidebar().querySelector('[aria-label="Recipes"]')).toBeNull();
	});
});

describe("the menu of a cell", () => {
	const items = () => [...document.querySelectorAll<HTMLElement>('[role="menuitem"]')];
	const menuOf = (el: HTMLElement) => {
		act(() => {
			el.dispatchEvent(new MouseEvent("contextmenu", { bubbles: true, cancelable: true }));
		});
		return items().map((i) => i.firstElementChild?.nextSibling?.textContent);
	};
	const pick = (label: string) => {
		click(named(document, '[role="menuitem"]', label));
		settle();
	};
	const close = () => press(document.querySelector('[role="menu"]') as HTMLElement, "Escape");
	const header = () => stage().querySelector("[data-viewer] header") as HTMLElement;
	const shows = () =>
		[...stage().querySelectorAll<HTMLElement>("[data-viewer]")].map((v) => v.dataset.viewer);

	it("has what can be done with it where it is, and restarts only a page that is open", () => {
		open({ cells: [...CELLS, plain("team")] });
		expect(menuOf(row("plan"))).toEqual([
			"Open",
			"Open to the side",
			"Open in a new desk",
			"Open in tray",
			"Copy link",
			"Add page inside",
		]);
		close();
		expect(menuOf(row("team"))).toEqual([
			"Open",
			"Open to the side",
			"Open in a new desk",
			"Open in tray",
			"Copy link",
			"Add page inside",
		]);
		close();
		expect(menuOf(header())).toEqual([
			"Open in a new desk",
			"Copy link",
			"Add page inside",
			"Restart",
		]);
		click(named(document, '[role="menuitem"]', "Restart"));
		expect(space.heard.at(-1)).toMatchObject({ event: "page.restart", page: "growth" });
	});

	it("opens a cell to the side, in a new desk, and in full again", () => {
		open({ cells: [...CELLS, plain("team")] });
		menuOf(row("plan"));
		pick("Open to the side");
		expect(shows()).toEqual(["growth", "plan"]);
		menuOf(row("team"));
		pick("Open to the side");
		expect(shows()).toEqual(["growth", "plan", "team"]);
		expect(document.title).toBe("team · Untitled");
		expect(menuOf(header())).toEqual([
			"Open in full",
			"Open in tray",
			"Copy link",
			"Add page inside",
			"Restart",
		]);
		pick("Open in full");
		expect(shows()).toEqual(["growth"]);
		menuOf(header());
		pick("Open in a new desk");
		expect(shows()).toEqual(["growth"]);
		expect(window.location.pathname).toMatch(/^\/d\//);
		menuOf(row("team"));
		pick("Open to the side");
		expect(shows()).toEqual(["growth", "team"]);
	});
});
