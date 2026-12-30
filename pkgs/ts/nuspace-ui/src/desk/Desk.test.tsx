// A desk on the stage of a window, against the played server
// (../testing/space.ts): what is drawn and open, the focus, closing, and the
// widths and shares. How it looks is checked in a real browser.

import { History } from "@nustackdev/nu-ui";
import { TooltipProvider } from "@softstone/ui";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import "../cell/Cell";
import { knownDesks } from "../core/desks";
import { resetRouter } from "../core/router";
import { type Desk, type Item, type Link, type Pane, register } from "../core/wire";
import { Shell } from "../shell/Shell";
import { openSpace, page, plain, type Space } from "../testing/space";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
globalThis.ResizeObserver ??= class {
	observe() {}
	unobserve() {}
	disconnect() {}
} as unknown as typeof ResizeObserver;
Element.prototype.scrollIntoView ??= () => {};

register("PageRun", { component: ({ path }) => <div data-testid="page">{path.join("/")}</div> });

const L = (cell: string, params = {}): Link => ({ cell, params });
const pane = (cell: string, share = 1, recent?: Link): Pane => ({
	share,
	original: L(cell),
	...(recent && { recent }),
});
const strip = (id: string, ...columns: Pane[][]): Item => ({
	id,
	kind: "strip",
	columns: columns.map((panes) => ({ panes })),
});

const WORK: Desk = {
	name: "Work",
	items: [
		strip("s", [pane("growth")], [pane("plan", 0.5), pane("team", 0.5)]),
		{ id: "o", kind: "cell", original: L("plan"), recent: L("notes", { tab: "1" }) },
	],
};
const DESKS = { work: WORK, empty: { name: "Empty", items: [] } };
const CELLS = [page("growth"), page("plan"), page("notes"), plain("team")];

let host: HTMLDivElement;
let root: Root;
let space: Space;

const settle = () => {
	for (let said = -1; said !== space.heard.length; ) {
		said = space.heard.length;
		act(() => space.answer());
	}
};
const go = (address: string) => {
	act(() => void History.push(address));
	settle();
};
const stage = () => host.querySelector("main") as HTMLElement;
const viewers = () => [...stage().querySelectorAll<HTMLElement>("[data-viewer]")];
const viewer = (cell: string) => viewers().find((el) => el.dataset.viewer === cell) as HTMLElement;
const columns = () =>
	[...stage().querySelectorAll("[data-column]")].map((c) =>
		[...c.querySelectorAll<HTMLElement>("[data-viewer]")].map((el) => el.dataset.viewer),
	);
const focused = () =>
	stage().querySelector<HTMLElement>("[data-focused] [data-viewer]")?.dataset.viewer;
const lists = () =>
	space.heard
		.filter((ev) => ev.event === "viewers.open")
		.map((ev) => (ev.cells as Link[]).map((link) => link.cell));
const button = (at: ParentNode, label: string) =>
	at.querySelector<HTMLElement>(`button[aria-label="${label}"]`) as HTMLElement;
const click = (el: HTMLElement) => {
	act(() => el.click());
	settle();
};

beforeEach(() => {
	window.history.replaceState(null, "", "/d/work/s");
	resetRouter();
	window.localStorage.clear();
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
	act(() => {
		space = openSpace({ cells: CELLS, desks: DESKS });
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
	act(() => root.unmount());
	act(() => space.close());
	host.remove();
});

it("draws the panes of a strip in their columns, each open at its place", () => {
	expect(columns()).toEqual([["growth"], ["plan", "team"]]);
	expect(lists()).toEqual([["growth", "plan", "team"]]);
	expect(viewer("growth").textContent).toContain(space.at("growth")?.join("/"));
	expect(viewer("team").querySelector("h1")?.textContent).toBe("team");
	expect(stage().querySelector("[data-desk-header]")?.textContent).toBe("Work");
	expect(document.title).toBe("growth · Work");
});

it("moves the focus on a press, which opens nothing", () => {
	expect(focused()).toBe("growth");
	const press = new Event("pointerdown", { bubbles: true });
	act(() => void viewer("team").querySelector("h1")?.dispatchEvent(press));
	settle();
	expect(focused()).toBe("team");
	expect(document.title).toBe("team · Work");
	expect(lists()).toHaveLength(1);
	expect(window.location.pathname).toBe("/d/work/s");
});

it("closes a pane, and the ones left go on", () => {
	const growth = space.at("growth");
	click(button(viewer("plan"), "Close"));
	expect(columns()).toEqual([["growth"], ["team"]]);
	click(button(viewer("team"), "Close"));
	// One pane left is a Cell alone, over all of the stage.
	expect(columns()).toEqual([]);
	expect(viewers().map((el) => el.dataset.viewer)).toEqual(["growth"]);
	expect(space.at("growth")).toEqual(growth);
	expect(lists().at(-1)).toEqual(["growth"]);
	click(button(viewer("growth"), "Close"));
	expect(window.location.pathname).toBe("/d/work/o");
	expect(viewers().map((el) => el.dataset.viewer)).toEqual(["notes"]);
	expect(space.heard.filter((ev) => ev.event === "viewers.open").at(-1)?.cells).toEqual([
		L("notes", { tab: "1" }),
	]);
	click(button(viewer("notes"), "Close"));
	expect(stage().textContent).toContain("This desk is empty");
	expect(document.title).toBe("Work");
});

it("says that a cell isn't in the space, and can be closed", () => {
	act(() => space.detach("plan"));
	expect(viewer("plan").textContent).toContain("Nothing is at this address");
	expect(viewer("growth").textContent).toContain(space.at("growth")?.join("/"));
	act(() => space.add(page("plan")));
	expect(viewer("plan").textContent).toContain(space.at("plan")?.join("/"));
});

it("leaves the desk by its close, which keeps it, for the first page", () => {
	go("/id/notes");
	go("/d/empty");
	expect(stage().textContent).toContain("This desk is empty");
	click(button(stage(), "Close Empty"));
	expect(window.location.pathname).toBe("/c/growth");
	expect(Object.keys(knownDesks() ?? {})).toEqual(["work", "empty"]);
	go("/d/work");
	expect(window.location.pathname).toBe("/d/work/s");
	go("/d/nope");
	expect(stage().textContent).toContain("Nothing is at this address");
});

describe("resizing", () => {
	/** Drag the handle `at` px along, with a stop on the way. */
	const drag = (handle: Element, axis: "clientX" | "clientY", px: number) => {
		const say = (type: string, at: number) => {
			const e = new MouseEvent(type, { bubbles: true, cancelable: true, button: 0, [axis]: at });
			act(() => void handle.dispatchEvent(e));
		};
		say("pointerdown", 0);
		say("pointermove", px / 2);
		say("pointermove", px);
		say("pointerup", px);
	};
	const handles = () => [...stage().querySelectorAll('[data-column] > [aria-hidden="true"]')];
	const column = (nr: number) => {
		const item = knownDesks()?.work.items[0];
		return item?.kind === "strip" ? item.columns[nr] : undefined;
	};
	const size = (el: Element, name: string, px: number) =>
		Object.defineProperty(el, name, { value: px, configurable: true });
	const writes = () => space.heard.filter((ev) => ev.event === "items.write");

	it("writes the width of a column once, never under the least", () => {
		size(stage().querySelector("[data-column]") as Element, "offsetWidth", 600);
		const [first] = handles();
		size(first.closest("[data-slot=scroll-area]") as Element, "clientWidth", 1000);
		drag(first, "clientX", 100);
		expect(column(0)?.width).toBe(700);
		expect(writes()).toHaveLength(1);
		drag(first, "clientX", -900);
		expect(column(0)?.width).toBe(400);
		drag(first, "clientX", 900);
		expect(column(0)?.width).toBe(994);
		drag(first, "clientX", 0);
		expect(writes()).toHaveLength(3);
	});

	it("writes the shares of a column", () => {
		const second = stage().querySelectorAll("[data-column]")[1];
		size(second, "clientHeight", 1000);
		const share = second.querySelector('[data-column] > div > [aria-hidden="true"]');
		drag(share as Element, "clientY", 200);
		expect(column(1)?.panes.map((p) => Number(p.share.toFixed(6)))).toEqual([0.7, 0.3]);
	});
});
