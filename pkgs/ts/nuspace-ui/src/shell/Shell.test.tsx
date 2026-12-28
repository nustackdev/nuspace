// The window, from the first frame to a Page that fails, against the played
// server (../testing/space.ts). What the keys and the menus do is here; what
// CSS and the layout do is checked in a real browser.

import { History, TooltipProvider } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { register } from "../core/wire";
import { closeAddPage } from "../sidebar/add";
import { block, openSpace, page, RECIPES, type Space, type SpaceOptions } from "../testing/space";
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
}

/** The server takes what it heard, the moves of the page too, as `nav` is not mounted. */
const answer = () => act(() => space.answer());
const move = () => act(() => space.go(History.current().url));

const sidebar = () => host.querySelector<HTMLElement>("aside") as HTMLElement;
const stage = () => host.querySelector<HTMLElement>("main") as HTMLElement;
const rows = () =>
	[...sidebar().querySelectorAll<HTMLElement>("[data-row-page]")].map(
		(r) => `${"  ".repeat(Number(r.getAttribute("aria-level")) - 1)}${r.dataset.rowPage}`,
	);
const row = (id: string) =>
	sidebar().querySelector<HTMLElement>(`[data-row-page="${id}"]`) as HTMLElement;
const selected = () =>
	sidebar().querySelector<HTMLElement>('[aria-selected="true"]')?.dataset.rowPage ?? null;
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
		move();
		expect(selected()).toBe("growth");
	});
});

describe("the sidebar", () => {
	it("opens a page by its row, with the ones above it unfolded", () => {
		open();
		expect(rows()).toEqual(["growth", "plan"]);
		expect(selected()).toBe("growth");
		click(row("plan").querySelector("a") as HTMLElement);
		expect(window.location.pathname).toBe("/c/@plan");
		move();
		expect(selected()).toBe("plan");
		expect(document.title).toBe("plan");

		act(() => space.go("/c/@notes"));
		expect(rows()).toEqual(["growth", "  release", "    notes", "plan"]);
		expect(selected()).toBe("notes");
		const rail = host.querySelectorAll("aside")[1];
		expect(rail.querySelector('[aria-current="page"]')?.getAttribute("href")).toBe("/c/@growth");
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

	it("says so under a page with none inside, once it knows", () => {
		open();
		click(button(row("plan"), "Expand"));
		expect(sidebar().textContent).not.toContain("No pages inside");
		answer();
		expect(sidebar().textContent).toContain("No pages inside");
		click(button(sidebar(), "Collapse all"));
		answer();
		expect(sidebar().textContent).not.toContain("No pages inside");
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
		expect(document.activeElement).toBe(row("plan"));
		press(row("plan"), "ArrowUp");
		press(row("release"), "ArrowLeft");
		expect(document.activeElement).toBe(row("growth"));
		press(row("growth"), "ArrowLeft");
		expect(rows()).toEqual(["growth", "plan"]);
		press(row("growth"), "ArrowDown");
		press(row("plan"), "Enter");
		expect(window.location.pathname).toBe("/c/@plan");
	});
});

describe("adding a page", () => {
	const items = () => [...document.querySelectorAll<HTMLElement>("[cmdk-item]")];

	it("starts in an empty space, and opens the page once it is there", () => {
		open({ cells: [] });
		expect(sidebar().textContent).toContain("Add a page");
		click(named(stage(), "button", "Add a page"));
		expect(items().map((i) => i.dataset.value)).toEqual(["nuspace.page"]);
		click(items()[0]);
		expect(items()).toEqual([]);
		expect(space.heard.at(-1)).toMatchObject({
			event: "page.add",
			recipe: "nuspace.page",
			parent: "root",
		});
		expect(window.location.pathname).toBe("/");
		answer();
		expect(window.location.pathname).toMatch(/^\/c\/@new-page-/);
		move();
		expect(rows()).toHaveLength(1);
		expect(selected()).not.toBeNull();
	});

	it("goes inside the page of the row that has the keyboard, by the keys", () => {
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

	it("folds the other packages, and the arrows open the one they step into", () => {
		const meme = { ...RECIPES[0], id: "demos.memes", title: "Memes" };
		open({ cells: CELLS, recipes: [meme, ...RECIPES] });
		click(button(row("plan"), "Add page in plan"));
		const shown = () =>
			items()
				.filter((i) => !i.closest("[hidden]"))
				.map((i) => i.dataset.value);
		expect(shown()).toEqual(["nuspace.page"]);
		press(document.querySelector("[cmdk-input]") as HTMLElement, "ArrowDown");
		expect(shown()).toEqual(["nuspace.page", "demos.memes"]);
		press(document.querySelector("[cmdk-input]") as HTMLElement, "Enter");
		expect(space.heard.at(-1)).toMatchObject({ recipe: "demos.memes", parent: "plan" });
	});
});

describe("the menu of a page", () => {
	const menuOf = (el: HTMLElement) => {
		act(() => {
			el.dispatchEvent(new MouseEvent("contextmenu", { bubbles: true, cancelable: true }));
		});
		return [...document.querySelectorAll<HTMLElement>('[role="menuitem"]')].map(
			(i) => i.firstElementChild?.nextSibling?.textContent,
		);
	};

	it("restarts only the page that is open", () => {
		open();
		expect(menuOf(row("plan"))).toEqual(["Copy link", "Add page inside"]);
		press(document.querySelector('[role="menu"]') as HTMLElement, "Escape");
		expect(menuOf(stage().querySelector("header") as HTMLElement)).toEqual([
			"Copy link",
			"Add page inside",
			"Restart",
		]);
		click(named(document, '[role="menuitem"]', "Restart"));
		expect(space.heard.at(-1)).toMatchObject({ event: "page.restart", page: "growth" });
	});
});
