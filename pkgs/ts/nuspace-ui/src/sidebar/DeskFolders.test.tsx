// The desks in the sidebar of a window, against the played server
// (../testing/space.ts): the folders and what their titles do, the rows and
// theirs, what is selected, and what each row is dragged as and takes.
//
// Nothing is laid out here, so a row's box is stubbed 28px tall and 200px wide
// for the drops: y 2 is its top edge, 14 its middle, 26 its bottom edge, and x
// 50 its left half, 150 its right.

import { ROVING_KEY, TooltipProvider } from "@softstone/ui";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../cell/Cell";
import { knownDesks } from "../core/desks";
import { focusedCell, resetRouter } from "../core/router";
import { type Desk, type Link, register } from "../core/wire";
import { Shell } from "../shell/Shell";
import { openSpace, page, type Space } from "../testing/space";
import { SETTLE_MS } from "./drag";
import {
	arrowMove,
	columnKey,
	folderRows,
	itemKey,
	paneKey,
	resetFolders,
	rowAim,
	selectedKey,
} from "./folders";

const dropOn = vi.hoisted(() => vi.fn());
vi.mock("../desk/dnd", async (actual) => ({
	...(await actual<typeof import("../desk/dnd")>()),
	dropOn,
}));

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
globalThis.ResizeObserver ??= class {
	observe() {}
	unobserve() {}
	disconnect() {}
} as unknown as typeof ResizeObserver;
Element.prototype.scrollIntoView ??= () => {};
register("PageRun", { component: () => <div data-testid="page" /> });

const L = (cell: string, params: Record<string, string> = {}): Link => ({ cell, params });

const W = "desk0001";
const F = "desk0002";

/**
 * Work: x alone; a strip of y, then z over w; p navigated to q; a strip
 * whose one pane is navigated (r to s) next to t.
 */
const WORK: Desk = {
	name: "Work",
	items: [
		{ id: "item01", kind: "cell", original: L("x") },
		{
			id: "strip1",
			kind: "strip",
			columns: [
				{ panes: [{ share: 1, original: L("y") }] },
				{
					panes: [
						{ share: 0.5, original: L("z") },
						{ share: 0.5, original: L("w") },
					],
				},
			],
		},
		{ id: "item02", kind: "cell", original: L("p"), recent: L("q", { run: "43" }) },
		{
			id: "strip2",
			kind: "strip",
			columns: [
				{ panes: [{ share: 1, original: L("r"), recent: L("s") }] },
				{ panes: [{ share: 1, original: L("t") }] },
			],
		},
	],
};
const FAV: Desk = { name: "Favorites", items: [{ id: "fav001", kind: "cell", original: L("f") }] };

let host: HTMLDivElement;
let root: Root;
let space: Space;

const settled = () => {
	for (let said = -1; said !== space.heard.length; ) {
		said = space.heard.length;
		act(() => space.answer());
	}
};

/** A window at `address` with these desks, once all is drawn. */
function open(address = "/", desks: Record<string, Desk> = { [W]: WORK }) {
	window.history.replaceState(null, "", address);
	resetRouter();
	act(() => {
		space = openSpace({
			cells: ["x", "y", "z", "w", "p", "q", "r", "s", "t", "f"].map((id) =>
				page(id, "root", { name: id.toUpperCase() }),
			),
			desks,
		});
	});
	act(() =>
		root.render(
			<TooltipProvider>
				<Shell />
			</TooltipProvider>,
		),
	);
	settled();
}

beforeEach(() => {
	window.localStorage.clear();
	resetFolders();
	dropOn.mockClear();
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
});

afterEach(() => {
	act(() => root.unmount());
	act(() => space.close());
	host.remove();
});

const folderOf = (name: string) => host.querySelector<HTMLElement>(`section[aria-label="${name}"]`);
const headOf = (name: string) =>
	folderOf(name)?.querySelector<HTMLElement>("button[aria-expanded]")?.parentElement ?? null;
/** Between those of New, and of the space and the Recipes. */
const names = () =>
	[...(host.querySelector("aside")?.querySelectorAll("section") ?? [])]
		.map((s) => s.getAttribute("aria-label"))
		.slice(1, -2);
const rowOf = (key: string) => host.querySelector<HTMLElement>(`[${ROVING_KEY}="${key}"]`);
const linkOf = (key: string) => rowOf(key)?.querySelector<HTMLAnchorElement>("a") as HTMLElement;
const keysIn = (name: string) =>
	[...(folderOf(name)?.querySelectorAll(`[${ROVING_KEY}]`) ?? [])].map((r) =>
		r.getAttribute(ROVING_KEY),
	);
const button = (at: ParentNode | null, label: string) =>
	at?.querySelector<HTMLElement>(`button[aria-label="${label}"]`) as HTMLElement;
const click = (el: HTMLElement) => {
	act(() => el.click());
	settled();
};
const work = () => knownDesks()?.[W] as Desk;
const selected = () =>
	[...host.querySelectorAll('[aria-selected="true"]')].map((r) => r.getAttribute(ROVING_KEY));

describe("a folder", () => {
	it("is there for each desk, in their order, and an empty one says what to do", () => {
		open("/", { [F]: FAV, [W]: { name: "Empty", items: [] } });
		expect(names()).toEqual(["Favorites", "Empty"]);
		expect(folderOf("Empty")?.querySelector('[role="tree"]')?.textContent).toBe(
			"Add or drop a page",
		);
	});

	it("folds by its title, which opens nothing", () => {
		open();
		const title = headOf("Work")?.querySelector("button") as HTMLElement;
		const at = window.location.pathname;
		click(title);
		expect(keysIn("Work")).toEqual([]);
		click(title);
		expect(keysIn("Work").length).toBeGreaterThan(0);
		expect(window.location.pathname).toBe(at);
	});

	it("is made by New desk, and gone to", () => {
		open();
		click(rowOf("+desk") as HTMLElement);
		expect(names()).toEqual(["Work", "Untitled"]);
		const made = Object.entries(knownDesks() ?? {}).find(([id]) => id !== W);
		expect(made?.[1]).toEqual({ name: "Untitled", items: [] });
		expect(window.location.pathname).toBe(`/d/${made?.[0]}`);
	});

	it("is renamed in its place", () => {
		open();
		click(button(folderOf("Work"), "Rename Work"));
		const input = host.querySelector<HTMLInputElement>('input[aria-label="Rename Work"]');
		act(() => {
			if (input) input.value = " Research ";
			input?.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
		});
		expect(work().name).toBe("Research");
		expect(names()).toEqual(["Research"]);
	});

	it("is deleted at once, and the window that shows it goes on", () => {
		open(`/d/${W}/item01`, { [W]: WORK, [F]: FAV });
		click(button(folderOf("Work"), "Delete Work"));
		expect(names()).toEqual(["Favorites"]);
		expect(window.location.pathname).toBe("/c/X");
	});

	it("gets a new page by the row of an empty one, which goes there", () => {
		open("/", { [W]: { name: "Empty", items: [] } });
		click(rowOf(keysIn("Empty")[0] as string) as HTMLElement);
		click(document.querySelector("[role='option']") as HTMLElement);
		const [item] = work().items;
		expect(item).toMatchObject({
			kind: "cell",
			original: { cell: expect.stringMatching(/^new-/) },
		});
		expect(window.location.pathname).toBe(`/d/${W}/${item.id}`);
	});
});

describe("the rows", () => {
	beforeEach(() => open());

	it("have the items in order, the panes of a strip a step in, some of a column under it", () => {
		expect(keysIn("Work")).toEqual([
			itemKey(W, "item01"),
			itemKey(W, "strip1"),
			paneKey(W, "strip1", "y"),
			columnKey(W, "strip1", 1),
			paneKey(W, "strip1", "z"),
			paneKey(W, "strip1", "w"),
			itemKey(W, "item02"),
			itemKey(W, "strip2"),
			paneKey(W, "strip2", "s"),
			paneKey(W, "strip2", "t"),
		]);
		expect(rowOf(itemKey(W, "strip1"))?.textContent).toBe("Strip");
		expect(rowOf(itemKey(W, "item01"))?.getAttribute("aria-level")).toBe("1");
		expect(rowOf(paneKey(W, "strip1", "y"))?.getAttribute("aria-level")).toBe("2");
		expect(rowOf(paneKey(W, "strip1", "z"))?.getAttribute("aria-level")).toBe("3");
	});

	it("say what shows, and lead back to what was there: reset, or keep", () => {
		const row = () => rowOf(itemKey(W, "item02"));
		expect(button(rowOf(itemKey(W, "item01")), "Keep X")).toBeNull();
		expect(row()?.textContent).toBe("/Q");
		click(button(row(), "Reset to P"));
		expect(work().items[2]).toEqual({ id: "item02", kind: "cell", original: L("p") });
		const pane = rowOf(paneKey(W, "strip2", "s"));
		click(button(pane, "Keep S"));
		const strip = work().items[3];
		expect(strip.kind === "strip" && strip.columns[0].panes[0]).toEqual({
			share: 1,
			original: L("s"),
		});
	});

	it("say when a cell isn't in the space, and can be closed", () => {
		act(() => space.detach("x"));
		const row = rowOf(itemKey(W, "item01"));
		expect(row?.textContent).toBe("Missing");
		click(button(row, "Close Missing"));
		expect(rowOf(itemKey(W, "item01"))).toBeNull();
	});

	it("open their item, and that of a pane with its focus", () => {
		click(linkOf(itemKey(W, "item01")));
		expect(window.location.pathname).toBe(`/d/${W}/item01`);
		click(linkOf(paneKey(W, "strip1", "w")));
		expect(window.location.pathname).toBe(`/d/${W}/strip1`);
		expect(focusedCell()).toBe("w");
		click(linkOf(columnKey(W, "strip1", 1)));
		expect(focusedCell()).toBe("z");
	});

	it("fold by their chevrons, which open nothing", () => {
		const at = window.location.pathname;
		click(button(rowOf(columnKey(W, "strip1", 1)), "Collapse column"));
		expect(rowOf(paneKey(W, "strip1", "z"))).toBeNull();
		click(button(rowOf(itemKey(W, "strip1")), "Collapse strip"));
		expect(rowOf(paneKey(W, "strip1", "y"))).toBeNull();
		click(button(rowOf(itemKey(W, "strip1")), "Expand strip"));
		expect(rowOf(paneKey(W, "strip1", "y"))).not.toBeNull();
		expect(window.location.pathname).toBe(at);
	});

	it("take themselves off the desk", () => {
		const close = (key: string) =>
			click(rowOf(key)?.querySelector('[aria-label^="Close"]') as HTMLElement);
		const ids = () => work().items.map((i) => i.id);
		close(paneKey(W, "strip1", "w"));
		expect(rowOf(columnKey(W, "strip1", 1))).toBeNull();
		close(itemKey(W, "item01"));
		expect(ids()).toEqual(["strip1", "item02", "strip2"]);
		close(itemKey(W, "strip2"));
		expect(ids()).toEqual(["strip1", "item02"]);
		close(paneKey(W, "strip1", "z"));
		// One pane left: a Cell alone, in the place of the strip.
		expect(work().items[0]).toEqual({ id: "strip1", kind: "cell", original: L("y") });
	});
});

describe("what is selected", () => {
	it("is on a desk the row of its item or of the pane in focus, and nothing in the tree", () => {
		open(`/d/${W}/item02`);
		expect(selected()).toEqual([itemKey(W, "item02")]);
		click(linkOf(paneKey(W, "strip1", "z")));
		expect(selected()).toEqual([paneKey(W, "strip1", "z")]);
	});

	it("is the row in the tree of a cell by itself, which leaves the desk as it is", () => {
		open(`/d/${W}/strip1`);
		click(linkOf("z"));
		expect(window.location.pathname).toBe("/c/Z");
		expect(selected()).toEqual(["z"]);
		expect(work()).toEqual(WORK);
	});

	it("falls back to the nearest row still drawn while the focused one is folded away", () => {
		const strip = WORK.items[1];
		const folds = new Set([columnKey(W, "strip1", 1)]);
		expect(selectedKey(W, strip, "w", folds)).toBe(columnKey(W, "strip1", 1));
		expect(selectedKey(W, strip, "w", new Set([itemKey(W, "strip1")]))).toBe(itemKey(W, "strip1"));
		expect(selectedKey(W, strip, "w", new Set())).toBe(paneKey(W, "strip1", "w"));
		expect(selectedKey(W, WORK.items[0], "x", new Set())).toBe(itemKey(W, "item01"));
	});
});

it("puts the desks in order by their titles", () => {
	open("/", {
		a: { name: "A", items: [] },
		b: { name: "B", items: [] },
		c: { name: "C", items: [] },
	});
	const fire = (type: string, name: string, y = 0) => {
		const e = new Event(type, { bubbles: true, cancelable: true });
		Object.assign(e, { dataTransfer: { types: [], setData: () => {} }, clientX: 0, clientY: y });
		const head = headOf(name) as HTMLElement;
		head.getBoundingClientRect = () => ({ top: 0, left: 0, height: 28, width: 200 }) as DOMRect;
		act(() => void head.dispatchEvent(e));
	};
	const drag = (from: string, to: string, y: number) => {
		fire("dragstart", from);
		fire("dragover", to, y);
		expect(headOf(to)?.querySelector("[data-desk-line]")).not.toBeNull();
		fire("drop", to, y);
		settled();
	};
	drag("A", "B", 20);
	expect(names()).toEqual(["B", "A", "C"]);
	drag("C", "B", 5);
	expect(names()).toEqual(["C", "B", "A"]);
	drag("C", "A", 20);
	expect(names()).toEqual(["B", "A", "C"]);
	expect(host.querySelector("[data-desk-line]")).toBeNull();
});

describe("drop targets", () => {
	function carrying(data: Record<string, string>) {
		return {
			types: Object.keys(data),
			getData: (k: string) => data[k] ?? "",
			setData: (k: string, v: string) => {
				data[k] = v;
			},
			effectAllowed: "",
			dropEffect: "",
		};
	}

	function fire(type: string, el: HTMLElement | null, dataTransfer: object, y = 14, x = 50) {
		const e = new Event(type, { bubbles: true, cancelable: true });
		Object.assign(e, { dataTransfer, clientY: y, clientX: x });
		act(() => {
			el?.dispatchEvent(e);
		});
		return e;
	}

	// A row's drop box is the box around it (`data-drop-row`): give both a row's size.
	function box(el: HTMLElement | null) {
		const rect = () => ({ top: 0, left: 0, height: 28, width: 200 }) as DOMRect;
		const row = el?.closest<HTMLElement>("[data-drop-row]");
		for (const at of [el, row, row?.parentElement]) {
			if (at) at.getBoundingClientRect = rect;
		}
		return el;
	}

	/** A dragover that has rested on its row, so the row's edges reorder. */
	function settle(el: HTMLElement | null, dt: object, y = 14, x = 50) {
		fire("dragover", el, dt, y, x);
		vi.advanceTimersByTime(SETTLE_MS);
		return fire("dragover", el, dt, y, x);
	}

	function dropAt(el: HTMLElement | null, data: Record<string, string>, y = 14, x = 50) {
		box(el);
		const dt = carrying(data);
		settle(el, dt, y, x);
		fire("drop", el, dt, y, x);
	}

	const LINK = { kind: "link", link: L("n") };
	const cell = { "application/x-nuspace-link": JSON.stringify(LINK) };
	const strip = (drop: object) => ({ kind: "strip", desk: W, item: "strip1", drop });

	beforeEach(() => {
		vi.useFakeTimers({ toFake: ["Date"] });
		open("/", { [W]: WORK, [F]: FAV });
	});

	afterEach(() => {
		vi.useRealTimers();
	});

	it("a folder title: the end of the desk, its bottom edge once rested the top", () => {
		dropAt(headOf("Work"), cell);
		expect(dropOn).toHaveBeenLastCalledWith(LINK, { kind: "end", desk: W });
		// Just reached, the bottom edge is the middle too.
		const head = box(headOf("Work"));
		const dt = carrying(cell);
		fire("dragover", head, dt, 26);
		fire("drop", head, dt, 26);
		expect(dropOn).toHaveBeenLastCalledWith(LINK, { kind: "end", desk: W });
		// Rested: the top of the desk, the line over the first row.
		box(head);
		const later = carrying(cell);
		settle(head, later, 26);
		const line = document.querySelector<HTMLElement>("[data-drop-line]");
		expect(line?.closest("[data-drop-row]")?.getAttribute("data-drop-row")).toBe(
			itemKey(W, "item01"),
		);
		expect(line?.textContent).toBe("Pin");
		fire("drop", head, later, 26);
		expect(dropOn).toHaveBeenLastCalledWith(LINK, { kind: "between", desk: W, index: 0 });
	});

	it("under the last row: the end of the desk, at once, the line under it", () => {
		const tail = folderOf("Work")?.querySelector<HTMLElement>("[data-drop-tail]") ?? null;
		const dt = carrying(cell);
		expect(fire("dragover", tail, dt).defaultPrevented).toBe(true);
		expect(document.querySelector("[data-drop-line]")?.getAttribute("data-drop-line")).toBe(
			"after",
		);
		fire("drop", tail, dt);
		expect(dropOn).toHaveBeenLastCalledWith(LINK, { kind: "end", desk: W });
	});

	it("a Cell alone row: between items above and below, onto it in the middle by side", () => {
		const row = rowOf(itemKey(W, "item02"));
		dropAt(row, cell, 2);
		expect(dropOn).toHaveBeenLastCalledWith(LINK, { kind: "between", desk: W, index: 2 });
		dropAt(row, cell, 26);
		expect(dropOn).toHaveBeenLastCalledWith(LINK, { kind: "between", desk: W, index: 3 });
		dropAt(row, cell, 14, 50);
		expect(dropOn).toHaveBeenLastCalledWith(LINK, {
			kind: "onto",
			desk: W,
			item: "item02",
			edge: "left",
		});
		dropAt(row, cell, 14, 150);
		expect(dropOn).toHaveBeenLastCalledWith(LINK, {
			kind: "onto",
			desk: W,
			item: "item02",
			edge: "right",
		});
	});

	it("a strip row: between above, a last column in the middle, a first column below", () => {
		const row = rowOf(itemKey(W, "strip1"));
		dropAt(row, cell, 2);
		expect(dropOn).toHaveBeenLastCalledWith(LINK, { kind: "between", desk: W, index: 1 });
		dropAt(row, cell, 14);
		expect(dropOn).toHaveBeenLastCalledWith(LINK, strip({ at: 2 }));
		dropAt(row, cell, 26);
		expect(dropOn).toHaveBeenLastCalledWith(LINK, strip({ at: 0 }));
	});

	it("a pane row and a column group: inside the strip", () => {
		const y = rowOf(paneKey(W, "strip1", "y"));
		dropAt(y, cell, 2);
		expect(dropOn).toHaveBeenLastCalledWith(LINK, strip({ at: 0 }));
		dropAt(y, cell, 14);
		expect(dropOn).toHaveBeenLastCalledWith(LINK, strip({ cell: "y", edge: "bottom" }));
		dropAt(y, cell, 26);
		expect(dropOn).toHaveBeenLastCalledWith(LINK, strip({ at: 1 }));
		const group = rowOf(columnKey(W, "strip1", 1));
		dropAt(group, cell, 2);
		expect(dropOn).toHaveBeenLastCalledWith(LINK, strip({ at: 1 }));
		dropAt(group, cell, 14);
		expect(dropOn).toHaveBeenLastCalledWith(LINK, strip({ column: 1 }));
		dropAt(group, cell, 26);
		expect(dropOn).toHaveBeenLastCalledWith(LINK, strip({ cell: "z", edge: "top" }));
		const w = rowOf(paneKey(W, "strip1", "w"));
		dropAt(w, cell, 2);
		expect(dropOn).toHaveBeenLastCalledWith(LINK, strip({ cell: "w", edge: "top" }));
		dropAt(w, cell, 26);
		expect(dropOn).toHaveBeenLastCalledWith(LINK, strip({ at: 2 }));
	});

	it("an item and a pane from another desk land as their payloads", () => {
		const item = {
			"application/x-nuspace-item": JSON.stringify({ kind: "item", desk: F, item: "fav001" }),
		};
		dropAt(rowOf(itemKey(W, "item01")), item, 2);
		expect(dropOn).toHaveBeenLastCalledWith(
			{ kind: "item", desk: F, item: "fav001" },
			{ kind: "between", desk: W, index: 0 },
		);
		const pane = {
			"application/x-nuspace-pane": JSON.stringify({
				kind: "pane",
				desk: W,
				item: "strip2",
				cell: "t",
			}),
		};
		dropAt(rowOf(itemKey(F, "fav001")), pane, 26);
		expect(dropOn).toHaveBeenLastCalledWith(
			{ kind: "pane", desk: W, item: "strip2", cell: "t" },
			{ kind: "between", desk: F, index: 1 },
		);
	});

	it("offers nothing on the row that is dragged", () => {
		const row = box(rowOf(itemKey(W, "item01")));
		const data: Record<string, string> = {};
		const dt = carrying(data);
		fire("dragstart", row, dt);
		dt.types = Object.keys(data);
		expect(fire("dragover", row, dt, 14).defaultPrevented).toBe(false);
		fire("dragend", row, dt);
	});

	it("rings a row the drag just reached, and lines its edge once rested on it", () => {
		const line = () => document.querySelector<HTMLElement>("[data-drop-line]");
		const row = box(rowOf(itemKey(W, "item02")));
		const wrap = row?.closest<HTMLElement>("[data-drop-row]");
		const hint = () => row?.parentElement?.querySelector(":scope > [data-drop-hint]")?.textContent;
		// Just reached: the edge is the middle.
		fire("dragover", row, carrying(cell), 2);
		expect(line()).toBeNull();
		expect(row?.className).toContain("ring-doc-drop-line");
		expect(hint()).toBe("Open to the side");
		// Rested: the line on the gap right above it, at the folder's rows. No row moves.
		vi.advanceTimersByTime(SETTLE_MS);
		fire("dragover", row, carrying(cell), 2);
		expect(line()?.parentElement).toBe(wrap);
		expect(line()?.getAttribute("data-drop-line")).toBe("before");
		expect(line()?.style.left).toBe("calc(0.5rem)");
		expect(line()?.textContent).toBe("Pin");
		expect(document.querySelector("[data-drop-slot]")).toBeNull();
		// The 1px gap between rows is the zone's own: over it, the aim holds.
		const over = fire("dragover", wrap?.parentElement ?? null, carrying(cell), 40);
		expect(over.defaultPrevented).toBe(true);
		expect(line()?.textContent).toBe("Pin");
		// The middle still rings.
		fire("dragover", row, carrying(cell), 14);
		expect(line()).toBeNull();
		expect(hint()).toBe("Open to the side");
		// A stack two steps in.
		const w = box(rowOf(paneKey(W, "strip1", "w")));
		settle(w, carrying(cell), 2);
		expect(line()?.style.left).toBe("calc(3rem)");
		expect(line()?.textContent).toBe("Place above");
	});

	it("says why a cell the desk shows already takes no drop in it, and offers none", () => {
		const y = box(rowOf(paneKey(W, "strip1", "y")));
		const shown: Record<string, string> = {};
		// Dragged by its row in the tree, so the window knows what is coming.
		const row = host.querySelector<HTMLElement>(`[aria-label="Space"] [${ROVING_KEY}="z"]`);
		fire("dragstart", row, carrying(shown));
		const e = settle(y, carrying(shown), 14);
		expect(e.defaultPrevented).toBe(false);
		expect(y?.className).toContain("outline-dashed");
		expect(y?.parentElement?.querySelector("[data-drop-hint]")?.textContent).toBe(
			"Already in this desk",
		);
		// Nor between items: a desk holds a cell once.
		const item = box(rowOf(itemKey(W, "item01")));
		expect(settle(item, carrying(shown), 2).defaultPrevented).toBe(false);
		fire("dragend", row, {});
	});
});

describe("folder rows and aims (pure)", () => {
	it("draws a folded strip as its row only, and drops after it between items", () => {
		const rows = folderRows(W, WORK, new Set([itemKey(W, "strip1")]));
		expect(rows.map((r) => r.kind)).toEqual(["cell", "strip", "cell", "strip", "pane", "pane"]);
		expect(rowAim(W, rows[1], "after", "left").target).toEqual({
			kind: "between",
			desk: W,
			index: 2,
		});
	});
});

describe("arrows on folder rows, as on those of the tree", () => {
	const rows = folderRows(W, WORK, new Set());
	const at = (key: string) => rows.findIndex((r) => r.key === key);
	const move = (key: string, arrow: "ArrowLeft" | "ArrowRight") =>
		arrowMove(W, rows[at(key)], arrow, rows[at(key) + 1]);
	const strip = itemKey(W, "strip1");
	const column = columnKey(W, "strip1", 1);

	it("steps into an open strip or column, and unfolds a folded one", () => {
		expect(move(strip, "ArrowRight")).toEqual({ focus: paneKey(W, "strip1", "y") });
		expect(move(column, "ArrowRight")).toEqual({ focus: paneKey(W, "strip1", "z") });
		const folded = folderRows(W, WORK, new Set([strip]));
		expect(arrowMove(W, folded[1], "ArrowRight", folded[2])).toEqual({ fold: true });
	});

	it("folds an open strip or column, and climbs from a folded column to its strip", () => {
		expect(move(strip, "ArrowLeft")).toEqual({ fold: true });
		expect(move(column, "ArrowLeft")).toEqual({ fold: true });
		const folded = folderRows(W, WORK, new Set([column]));
		const c = folded.find((r) => r.key === column);
		expect(c && arrowMove(W, c, "ArrowLeft", undefined)).toEqual({ focus: strip });
	});

	it("climbs from a pane to its strip or column group, and does nothing on Right", () => {
		expect(move(paneKey(W, "strip1", "y"), "ArrowLeft")).toEqual({ focus: strip });
		expect(move(paneKey(W, "strip1", "z"), "ArrowLeft")).toEqual({ focus: column });
		expect(move(paneKey(W, "strip1", "y"), "ArrowRight")).toBeNull();
	});

	it("does nothing on a top level Cell alone, nor Left on a folded strip", () => {
		expect(move(itemKey(W, "item01"), "ArrowLeft")).toBeNull();
		expect(move(itemKey(W, "item01"), "ArrowRight")).toBeNull();
		const folded = folderRows(W, WORK, new Set([strip]));
		expect(arrowMove(W, folded[1], "ArrowLeft", folded[2])).toBeNull();
	});
});
