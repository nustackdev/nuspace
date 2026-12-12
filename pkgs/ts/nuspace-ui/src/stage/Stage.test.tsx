// The stage drawn in jsdom, one view per route: a strip (one row of columns
// at their px width, the end zone, panes by share), a plane item, a solo
// plane, the empty desk, pending and not found. Click focus, reveal, close per
// view, links navigating in place through the router, `slots.open` getting
// the shown slots, resizing, each drop target through `dropOn`, and what a
// pane header's drag carries per view.

import type { TreeFrame } from "@nustackdev/ui-core";
import { catchAnchors, flushOutbox, nodeAt, TooltipProvider, tree } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { applyDesksWrite, resetDesks } from "../core/desks";
import * as router from "../core/router";
import { notifyOp } from "../core/wire";
import { EMPTY_DESK, EMPTY_DESK_HINT } from "../desk/Desk";
import * as dnd from "../desk/dnd";
import { dragLink } from "../desk/linkDrag.testing";
import {
	type Desk as DeskShape,
	type Item,
	type Link,
	locate,
	MIN_WIDTH,
	type PlaneItem,
	type Strip,
	shownLinks,
} from "../desk/model";
import { slotPath } from "../slot/address";
import { NOT_FOUND_TEXT } from "../slot/NotFound";
import type { SlotRecord } from "../slot/shown";
import { SPACE } from "../space/store";
import { spaceOp } from "../space/testing";
import { closeTrayPane, getTrays, inTray, trayLink, trayPlane } from "../tray/store";
import { Stage } from "./Stage";

const { currentRoute, focusPane, onDeskWrite, openPane, paneRule, resetRouter } = router;
const { ITEM_MIME, PANE_MIME, PLANE_MIME } = dnd;

vi.mock("../core/wire", () => ({ notifyOp: vi.fn() }));
// What the desk header reads off the sidebar: not what is tested here.
vi.mock("../sidebar/api", () => ({
	deskLabel: (name: string) => name.trim() || "Desk",
	STRIP_TITLE: "Strip",
}));

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
globalThis.ResizeObserver ??= class {
	observe() {}
	unobserve() {}
	disconnect() {}
} as unknown as typeof ResizeObserver;

const ID = "desk0001";
const OTHER = "desk0002";
const EMPTY = "desk0003";
const VIEWER = ["shell", "viewer"];

const link = (plane: string, params: Record<string, string> = {}): Link => ({ plane, params });
const pane = (plane: string, share = 1, params: Record<string, string> = {}) => ({
	share,
	original: link(plane, params),
});

/** A strip: [a | b over c | d]. */
const STRIP: Strip = {
	id: "strip1",
	kind: "strip",
	columns: [
		{ width: 600, panes: [pane("a", 1, { q: "1" })] },
		{ panes: [pane("b", 0.75), pane("c", 0.25)] },
		{ width: 900, panes: [pane("d")] },
	],
};

/** A plane item saved on `e`, navigated to `f`. */
const LONE: PlaneItem = {
	id: "lone01",
	kind: "plane",
	original: link("e"),
	recent: link("f", { run: "43" }),
};

const WORK: DeskShape = { name: "Work", items: [STRIP, LONE] };

/** Another desk: a strip of x and y, and a plane item on w. */
const ELSEWHERE: DeskShape = {
	name: "Other",
	items: [
		{
			id: "other1",
			kind: "strip",
			columns: [{ panes: [pane("x")] }, { panes: [pane("y")] }],
		},
		{ id: "other2", kind: "plane", original: link("w") },
	],
};

const STRIP_URL = `/d/${ID}/strip1`;
const LONE_URL = `/d/${ID}/lone01`;

let host: HTMLDivElement;
let root: Root;

function feed(desks: Record<string, DeskShape>) {
	act(() => {
		applyDesksWrite(["shell", "desks"], { op: "set_desks", desks, order: Object.keys(desks) });
		applyDesksWrite(["shell", "desks"], {
			op: "set_roles",
			roles: { home: "", settings: "", search: "" },
		});
	});
}

const DESKS = { [ID]: WORK, [OTHER]: ELSEWHERE, [EMPTY]: { name: "Empty", items: [] } };

function draw(path: string) {
	window.history.replaceState(null, "", path);
	act(() => {
		root.render(
			<TooltipProvider>
				<Stage path={VIEWER} />
			</TooltipProvider>,
		);
	});
}

const all = (sel: string) => [...host.querySelectorAll<HTMLElement>(sel)];
const one = (sel: string) => host.querySelector(sel) as HTMLElement;
/** Close the pane showing `plane` from its `...` menu (its header's X closes it too). */
function closeFromMenu(plane: string) {
	const trigger = one(`[data-pane="${plane}"] [aria-label="Plane menu"]`);
	act(() => {
		trigger.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
	});
	const close = [...document.querySelectorAll<HTMLElement>('[role="menuitem"]')].find(
		(i) => i.textContent?.trim() === "Close",
	);
	if (!close) throw new Error("no Close in the pane menu");
	act(() => close.click());
}
let sent: TreeFrame[] = [];
/** Every `slots.open` the stage sent, its slot records. */
const opened = () => {
	flushOutbox();
	return sent
		.map((f) => f.payload as { event?: string; slots?: SlotRecord[] })
		.filter((p) => p.event === "slots.open")
		.map((p) => p.slots ?? []);
};
const ids = (slots: SlotRecord[] | undefined) => slots?.map((s) => s.slot);

/**
 * Land what the device feeds a slot showing `plane`: its plane's node in the
 * space store (`title`), and the Slot node with its trail.
 */
function landSlot(
	plane: string,
	{ title, trail = [] }: { title?: string; trail?: { id: string; title: string }[] },
) {
	act(() => {
		const nodes = [...trail, ...(title === undefined ? [] : [{ id: plane, title }])].map((n) => ({
			id: n.id,
			kind: "plane",
			name: n.id,
			title: n.title,
			classes: ["web"],
		}));
		if (nodes.length) spaceOp("set_nodes", { nodes });
		tree.getState().write(
			slotPath(VIEWER, plane).map((s) => [s, null]),
			{ plane, trail: trail.map((c) => c.id) },
		);
	});
}

/** The item the stage shows, from the route. */
function shownItem(): Item {
	const route = currentRoute();
	if (route.kind !== "item") throw new Error(`not on an item: ${route.kind}`);
	return route.item;
}

beforeEach(() => {
	resetRouter();
	resetDesks();
	vi.mocked(notifyOp).mockClear();
	sent = [];
	tree.getState().setSender((f) => sent.push(f));
	tree.getState().setWatchAll(true);
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
	tree.getState().remove(VIEWER);
	tree.getState().remove(SPACE);
	tree.getState().setSender(null);
	tree.getState().setWatchAll(false);
	vi.restoreAllMocks();
});

describe("a strip", () => {
	it("draws one row of columns and nothing after them", () => {
		feed(DESKS);
		draw(STRIP_URL);
		const row = one(`[data-desk="${ID}"]`);
		expect(row.dataset.item).toBe("strip1");
		expect(row.getAttribute("data-orientation")).toBe("horizontal");
		const columns = all("[data-column]");
		expect(columns).toHaveLength(3);
		expect(new Set(columns.map((c) => c.parentElement))).toEqual(
			new Set([columns[0].parentElement]),
		);
		expect(columns[0].parentElement?.lastElementChild).toBe(columns[2]);
	});

	it("draws columns side by side, panes stacked by share", () => {
		feed(DESKS);
		draw(STRIP_URL);
		const columns = all("[data-column]");
		expect(columns[0].style.width).toBe("600px");
		expect(columns[2].style.width).toBe("900px");
		const shares = [...columns[1].querySelectorAll<HTMLElement>("[data-share]")];
		expect(shares.map((s) => s.style.flexGrow)).toEqual(["0.75", "0.25"]);
		expect(shares.map((s) => s.querySelector("[data-pane]")?.getAttribute("data-pane"))).toEqual([
			"b",
			"c",
		]);
	});

	it("draws each pane's shown plane: its recent, else its original", () => {
		const navigated: DeskShape = {
			...WORK,
			items: [
				{
					...STRIP,
					columns: [
						{ panes: [{ share: 1, original: link("a"), recent: link("g") }] },
						STRIP.columns[1],
					],
				},
				LONE,
			],
		};
		feed({ [ID]: navigated });
		draw(STRIP_URL);
		expect(all("[data-pane]").map((p) => p.dataset.pane)).toEqual(["g", "b", "c"]);
	});

	it("gives each pane a header to drag by, with a close and a menu", () => {
		feed(DESKS);
		draw(STRIP_URL);
		expect(all("[data-pane-header]").map((h) => h.dataset.paneHeader)).toEqual([
			"a",
			"b",
			"c",
			"d",
		]);
		expect(all('[data-pane] [data-pane-header] [aria-label^="Close "]')).toHaveLength(4);
		expect(all('[data-pane] [aria-label="Plane menu"]')).toHaveLength(4);
	});

	it("focuses a pane on a click, per tab, its title bright and the others dimmed", () => {
		const writes = vi.fn();
		const off = onDeskWrite(writes);
		feed(DESKS);
		draw(STRIP_URL);
		act(() => {
			one('[data-pane="c"]').dispatchEvent(new MouseEvent("pointerdown", { bubbles: true }));
		});
		expect(all("[data-focused]").map((p) => p.dataset.pane)).toEqual(["c"]);
		const title = (id: string) =>
			host.querySelector(`[data-pane-header="${id}"] span.truncate`)?.className ?? "";
		expect(title("c")).toContain("text-text-primary");
		expect(title("a")).toContain("text-text-muted");
		expect(writes).not.toHaveBeenCalled();
		off();
	});

	it("does not move focus when a pane only takes DOM focus", () => {
		feed(DESKS);
		draw(STRIP_URL);
		act(() => focusPane(ID, "strip1", "a"));
		act(() => {
			one('[data-pane="d"]').dispatchEvent(new FocusEvent("focusin", { bubbles: true }));
		});
		expect(all("[data-focused]").map((p) => p.dataset.pane)).toEqual(["a"]);
	});

	it("closes a pane out of the strip", () => {
		const closePane = vi.spyOn(router, "closePane");
		feed(DESKS);
		draw(STRIP_URL);
		closeFromMenu("a");
		expect(closePane).toHaveBeenCalledWith(ID, "strip1", "a");
		expect(all("[data-pane]").map((p) => p.dataset.pane)).toEqual(["b", "c", "d"]);
	});

	it("closes a pane by its header's X too", () => {
		const closePane = vi.spyOn(router, "closePane");
		feed(DESKS);
		draw(STRIP_URL);
		const x = one('[data-pane="b"] [data-pane-header] button[aria-label^="Close "]');
		act(() => x.click());
		expect(closePane).toHaveBeenCalledWith(ID, "strip1", "b");
		expect(all("[data-pane]").map((p) => p.dataset.pane)).toEqual(["a", "c", "d"]);
	});

	it("draws each slot off the space store: the plane's title, untitled until it lands", () => {
		feed(DESKS);
		landSlot("b", { title: "Bee" });
		draw(STRIP_URL);
		expect(one('[data-pane-header="b"]').textContent).toContain("Bee");
		expect(one('[data-pane-header="a"]').textContent).toContain("Untitled");
	});

	it("drops a closed pane's node at once, the others kept", () => {
		feed(DESKS);
		landSlot("a", { title: "A" });
		landSlot("b", { title: "B" });
		draw(STRIP_URL);
		closeFromMenu("a");
		expect(nodeAt(slotPath(VIEWER, "a"))).toBeNull();
		expect(nodeAt(slotPath(VIEWER, "b"))).not.toBeNull();
	});

	it("asks again for a pane closed and reopened at once, and draws what lands for it", () => {
		feed(DESKS);
		landSlot("a", { title: "A" });
		draw(STRIP_URL);
		closeFromMenu("a");
		act(() =>
			dnd.dropOn(
				{ kind: "plane", link: link("a") },
				{ kind: "strip", desk: ID, item: "strip1", drop: { plane: "b", edge: "left" } },
			),
		);
		// Back in the strip, nothing of the closed open left: it waits for the server.
		expect(all("[data-pane]").map((p) => p.dataset.pane)).toContain("a");
		expect(nodeAt(slotPath(VIEWER, "a"))).toBeNull();
		expect(ids(opened().at(-1))).toContain("a");
		landSlot("a", { title: "A again" });
		expect(one('[data-pane-header="a"]').textContent).toContain("A again");
	});

	describe("scrolling a pane into view", () => {
		// jsdom has no scrollIntoView: record who asks for it.
		let shown: { id: string; behavior: string }[];
		beforeEach(() => {
			shown = [];
			HTMLElement.prototype.scrollIntoView = function (this: HTMLElement, arg?: unknown) {
				const opts = (arg ?? {}) as ScrollIntoViewOptions;
				shown.push({ id: this.dataset.pane ?? "", behavior: opts.behavior ?? "" });
			};
		});
		afterEach(() => {
			delete (HTMLElement.prototype as Partial<HTMLElement>).scrollIntoView;
		});

		it("follows the focused pane when its place changes, the focus unchanged", () => {
			feed(DESKS);
			draw(STRIP_URL);
			act(() => focusPane(ID, "strip1", "a"));
			shown = [];
			act(() =>
				dnd.dropOn(
					{ kind: "pane", desk: ID, item: "strip1", plane: "a" },
					{ kind: "strip", desk: ID, item: "strip1", drop: { plane: "b", edge: "right" } },
				),
			);
			const item = shownItem();
			expect(item.kind === "strip" && locate(item, "a")).toEqual({ column: 1, pane: 0 });
			expect(shown.map((s) => s.id)).toContain("a");
		});

		it("reveals a pane a sidebar row opens, in this strip or another", () => {
			feed(DESKS);
			draw(STRIP_URL);
			shown = [];
			act(() => openPane(ID, "strip1", "d"));
			expect(shown.at(-1)?.id).toBe("d");
			act(() => openPane(OTHER, "other1", "y"));
			const route = currentRoute();
			expect(route.kind === "item" && [route.desk, route.item.id]).toEqual([OTHER, "other1"]);
			expect(host.querySelector(`[data-desk="${OTHER}"]`)).not.toBeNull();
			expect(shown.at(-1)?.id).toBe("y");
		});
	});
});

describe("a plane item", () => {
	it("draws its shown plane alone, full size, with no row", () => {
		feed(DESKS);
		draw(LONE_URL);
		expect(all("[data-pane]").map((p) => p.dataset.pane)).toEqual(["f"]);
		expect(all("[data-column]")).toEqual([]);
		expect(one(`[data-desk="${ID}"]`).dataset.item).toBe("lone01");
		expect(all("[data-focused]")).toHaveLength(1);
	});

	it("closes the item out of its desk", () => {
		const closeItem = vi.spyOn(router, "closeItem");
		feed(DESKS);
		draw(LONE_URL);
		closeFromMenu("f");
		expect(closeItem).toHaveBeenCalledWith(ID, "lone01");
	});
});

describe("the desk header", () => {
	const header = () => host.querySelector<HTMLElement>("[data-desk-header]");

	it("names the desk and lists none of its items: the sidebar has them", () => {
		feed(DESKS);
		draw(STRIP_URL);
		expect(header()?.dataset.deskHeader).toBe(ID);
		expect(header()?.textContent).toContain("Work");
		expect(header()?.querySelectorAll("a")).toHaveLength(0);
	});

	it("is there on an empty desk", () => {
		feed(DESKS);
		draw(`/d/${EMPTY}`);
		expect(header()?.textContent).toContain("Empty");
	});

	it("is not on a solo plane", () => {
		feed(DESKS);
		draw("/c/@p_one");
		expect(header()).toBeNull();
	});

	it("closes the desk by leaving it for home, the desk kept", () => {
		const closeDesk = vi.spyOn(router, "closeDesk");
		feed(DESKS);
		draw(STRIP_URL);
		expect(header()?.querySelector('[aria-label^="Rename"]')).toBeNull();
		act(() => one('[data-desk-header] [aria-label="Close Work"]').click());
		expect(closeDesk).not.toHaveBeenCalled();
		expect(window.location.pathname).toBe("/");
		expect(header()).toBeNull();
	});
});

describe("solo, the empty desk, pending and not found", () => {
	it("draws a solo plane as one pane, no row, no close", () => {
		feed(DESKS);
		draw("/c/@p_one");
		expect(all("[data-pane]").map((p) => p.dataset.pane)).toEqual(["p_one"]);
		expect(all("[data-column]")).toEqual([]);
		expect(host.querySelector('[aria-label^="Close"]')).toBeNull();
		expect(all("[data-focused]")).toHaveLength(1);
	});

	it("draws an empty desk as the kit's empty state with a hint to drag a plane in", () => {
		feed(DESKS);
		draw(`/d/${EMPTY}`);
		expect(currentRoute().kind).toBe("desk");
		expect(host.querySelector("[data-pane]")).toBeNull();
		const empty = one('[data-slot="empty-state"]');
		expect(empty.textContent).toContain(EMPTY_DESK);
		expect(empty.textContent).toContain(EMPTY_DESK_HINT);
	});

	it("waits with a spinner until the desks and the roles land", () => {
		draw(STRIP_URL);
		expect(currentRoute().kind).toBe("pending");
		expect(host.querySelector("[data-pane]")).toBeNull();
		expect(host.querySelector('[data-slot="empty-state"]')).not.toBeNull();
	});

	it("draws a not found pane for a path that is no plane, desk or item url", () => {
		feed(DESKS);
		draw("/a/b/c");
		const pane = host.querySelector('section[data-not-found="url"]');
		expect(pane?.querySelector("header")).toBeNull();
		expect(pane?.textContent).toContain(NOT_FOUND_TEXT.url);
		expect(pane?.querySelector("a")?.textContent).toBe("Go home");
	});

	it("draws a not found pane for an unknown desk and a known desk's unknown item", () => {
		feed(DESKS);
		draw(`/d/zzzzzzzz/${LONE.id}`);
		expect(host.querySelector('section[data-not-found="desk"]')?.textContent).toContain(
			NOT_FOUND_TEXT.desk,
		);
		draw(`/d/${ID}/zzzzzz`);
		expect(host.querySelector('section[data-not-found="item"]')?.textContent).toContain(
			NOT_FOUND_TEXT.item,
		);
	});
});

describe("links inside the stage", () => {
	let release: () => void;
	beforeEach(() => {
		release = catchAnchors(host, paneRule);
		// Every pane a link is followed from has the one parent, on its own node.
		const trail = [{ id: "par", title: "Parent" }];
		for (const plane of ["c", "f", "p_one"]) landSlot(plane, { trail });
	});
	afterEach(() => release());

	const follow = (inPane: string) =>
		act(() =>
			(host.querySelector(`[data-pane="${inPane}"] a[href="/c/@par"]`) as HTMLElement).click(),
		);

	it("navigate the pane they are in, in place, writing its recent", () => {
		const writes: DeskShape[] = [];
		const off = onDeskWrite((_, desk) => writes.push(desk));
		feed(DESKS);
		draw(STRIP_URL);
		follow("c");
		expect(window.location.pathname).toBe(STRIP_URL);
		expect(writes).toHaveLength(1);
		expect(shownLinks(shownItem()).map((l) => l.plane)).toEqual(["a", "b", "par", "d"]);
		expect(all("[data-pane]").map((p) => p.dataset.pane)).toEqual(["a", "b", "par", "d"]);
		off();
	});

	it("navigate a plane item in place, writing its recent", () => {
		feed(DESKS);
		draw(LONE_URL);
		follow("f");
		expect(window.location.pathname).toBe(LONE_URL);
		const item = shownItem();
		expect(item.kind === "plane" && item.recent).toEqual(link("par"));
		expect(all("[data-pane]").map((p) => p.dataset.pane)).toEqual(["par"]);
	});

	it("just move the url on a solo plane", () => {
		const writes = vi.fn();
		const off = onDeskWrite(writes);
		feed(DESKS);
		draw("/c/@p_one");
		follow("p_one");
		expect(window.location.pathname).toBe("/c/@par");
		expect(writes).not.toHaveBeenCalled();
		off();
	});
});

describe("slots.open", () => {
	it("gets the strip's shown planes in order with their params, and again when the feed changes them", () => {
		feed(DESKS);
		draw(STRIP_URL);
		expect(opened().at(-1)).toEqual([
			{ slot: "a", plane: "a", params: { q: "1" }, viewer: "" },
			{ slot: "b", plane: "b", params: {}, viewer: "" },
			{ slot: "c", plane: "c", params: {}, viewer: "" },
			{ slot: "d", plane: "d", params: {}, viewer: "" },
		]);
		// Another tab's write, through the feed: this tab follows it.
		const moved: Item = { ...STRIP, columns: [STRIP.columns[2], ...STRIP.columns.slice(0, 2)] };
		feed({ ...DESKS, [ID]: { ...WORK, items: [moved, LONE] } });
		expect(all("[data-pane]").map((p) => p.dataset.pane)).toEqual(["d", "a", "b", "c"]);
		expect(ids(opened().at(-1))).toEqual(["d", "a", "b", "c"]);
	});

	it("gets a plane item's shown plane and its params", () => {
		feed(DESKS);
		draw(LONE_URL);
		expect(opened().at(-1)).toEqual([{ slot: "f", plane: "f", params: { run: "43" }, viewer: "" }]);
	});

	it("sends nothing on a focus move", () => {
		feed(DESKS);
		draw(STRIP_URL);
		const before = opened().length;
		act(() => focusPane(ID, "strip1", "d"));
		expect(opened()).toHaveLength(before);
	});
});

describe("resizing", () => {
	let writes: DeskShape[];
	let off: () => void;
	const size = (key: "clientWidth" | "clientHeight" | "offsetWidth", px: number) =>
		Object.defineProperty(HTMLElement.prototype, key, { configurable: true, get: () => px });

	beforeEach(() => {
		writes = [];
		off = onDeskWrite((_, desk) => writes.push(desk));
		size("clientWidth", 1206);
		size("clientHeight", 606);
		size("offsetWidth", 600);
	});

	afterEach(() => {
		off();
		delete (HTMLElement.prototype as { clientWidth?: number }).clientWidth;
		delete (HTMLElement.prototype as { clientHeight?: number }).clientHeight;
		delete (HTMLElement.prototype as { offsetWidth?: number }).offsetWidth;
	});

	const pointer = (target: EventTarget, type: string, at: { clientX?: number; clientY?: number }) =>
		act(() => {
			target.dispatchEvent(new MouseEvent(type, { bubbles: true, button: 0, ...at }));
		});

	const handles = () => all("[data-column] > [aria-hidden]:not(span)");
	const stripOf = (desk: DeskShape) => desk.items[0] as Strip;

	it("previews a column width from the width drawn and writes its px once, clamped, on release", () => {
		feed(DESKS);
		draw(STRIP_URL);
		const column = all("[data-column]")[0];
		expect(column.style.width).toBe("600px");
		const handle = handles()[0];
		pointer(handle, "pointerdown", { clientX: 600 });
		pointer(window, "pointermove", { clientX: 650 });
		expect(column.style.width).toBe("650px");
		pointer(window, "pointermove", { clientX: 5000 });
		expect(column.style.width).toBe("1200px");
		pointer(window, "pointermove", { clientX: 100 });
		expect(column.style.width).toBe(`${MIN_WIDTH}px`);
		expect(writes).toHaveLength(0);
		pointer(window, "pointerup", { clientX: 100 });
		expect(writes).toHaveLength(1);
		expect(stripOf(writes[0]).columns[0].width).toBe(MIN_WIDTH);
		expect(all("[data-column]")[0].style.width).toBe(`${MIN_WIDTH}px`);
	});

	it("writes a column's shares once on release", () => {
		feed(DESKS);
		draw(STRIP_URL);
		const column = all("[data-column]")[1];
		const share = column.querySelector("[data-share]") as HTMLElement;
		const handle = share.querySelector(":scope > [aria-hidden]:not(span)") as HTMLElement;
		pointer(handle, "pointerdown", { clientY: 300 });
		pointer(window, "pointermove", { clientY: 240 });
		pointer(window, "pointermove", { clientY: 270 });
		expect(writes).toHaveLength(0);
		pointer(window, "pointerup", { clientY: 270 });
		expect(writes).toHaveLength(1);
		const [b, c] = stripOf(writes[0]).columns[1].panes;
		expect(b.share).toBeCloseTo(0.7, 9);
		expect(c.share).toBeCloseTo(0.3, 9);
	});

	it("writes nothing for a press that never travels", () => {
		feed(DESKS);
		draw(STRIP_URL);
		const handle = handles()[0];
		pointer(handle, "pointerdown", { clientX: 600 });
		pointer(window, "pointerup", { clientX: 600 });
		expect(writes).toHaveLength(0);
	});
});

describe("dropping", () => {
	/** A drag event carrying `payload` under `mime`, as the browser hands it to the stage. */
	function drag(
		target: Element,
		type: "dragover" | "drop",
		mime: string,
		payload: string,
		x: number,
		y: number,
	) {
		const event = new Event(type, { bubbles: true, cancelable: true });
		Object.assign(event, {
			clientX: x,
			clientY: y,
			dataTransfer: {
				types: [mime],
				getData: (m: string) => (m === mime && type === "drop" ? payload : ""),
				dropEffect: "none",
			},
		});
		act(() => {
			target.dispatchEvent(event);
		});
		return event;
	}

	const rect = (el: Element) => {
		(el as HTMLElement).getBoundingClientRect = () =>
			({ left: 0, top: 0, width: 400, height: 200 }) as DOMRect;
	};

	const plane = (id: string) => JSON.stringify(link(id));

	afterEach(() => dnd.endDrag());

	it("in a strip: a pane's edge as a new column there, drawn as its region", () => {
		const dropOn = vi.spyOn(dnd, "dropOn");
		feed(DESKS);
		draw(STRIP_URL);
		const c = one('[data-pane="c"]');
		rect(c);
		const over = drag(c, "dragover", PLANE_MIME, "", 380, 100);
		expect(over.defaultPrevented).toBe(true);
		expect(one("[data-drop-region]").textContent).toBe("New column");
		drag(c, "drop", PLANE_MIME, plane("z"), 380, 100);
		expect(dropOn).toHaveBeenCalledWith(
			{ kind: "plane", link: link("z") },
			{ kind: "strip", desk: ID, item: "strip1", drop: { plane: "c", edge: "right" } },
		);
		const item = shownItem();
		expect(item.kind === "strip" && locate(item, "z")).toEqual({ column: 2, pane: 0 });
		expect(host.querySelector("[data-drop-region]")).toBeNull();
	});

	it("in a strip: a pane's half as stacked there, for a pane from another desk", () => {
		const dropOn = vi.spyOn(dnd, "dropOn");
		feed(DESKS);
		draw(STRIP_URL);
		const a = one('[data-pane="a"]');
		rect(a);
		const payload = JSON.stringify({ desk: OTHER, item: "other1", plane: "x" });
		drag(a, "dragover", PANE_MIME, payload, 200, 150);
		expect(one("[data-drop-region]").textContent).toBe("Place below");
		drag(a, "drop", PANE_MIME, payload, 200, 150);
		expect(dropOn).toHaveBeenCalledWith(
			{ kind: "pane", desk: OTHER, item: "other1", plane: "x" },
			{ kind: "strip", desk: ID, item: "strip1", drop: { plane: "a", edge: "bottom" } },
		);
		const item = shownItem();
		expect(item.kind === "strip" && locate(item, "x")).toEqual({ column: 0, pane: 1 });
	});

	it("in a strip: nothing off the panes, the last pane's right edge is the end", () => {
		const dropOn = vi.spyOn(dnd, "dropOn");
		feed(DESKS);
		draw(STRIP_URL);
		const columns = one("[data-column]").parentElement as Element;
		expect(drag(columns, "dragover", ITEM_MIME, "", 10, 10).defaultPrevented).toBe(false);
		const d = one('[data-pane="d"]');
		rect(d);
		drag(d, "dragover", ITEM_MIME, "", 390, 100);
		const payload = JSON.stringify({ desk: OTHER, item: "other2" });
		drag(d, "drop", ITEM_MIME, payload, 390, 100);
		expect(dropOn).toHaveBeenCalledWith(
			{ kind: "item", desk: OTHER, item: "other2" },
			{ kind: "strip", desk: ID, item: "strip1", drop: { plane: "d", edge: "right" } },
		);
		expect(shownLinks(shownItem()).map((l) => l.plane)).toEqual(["a", "b", "c", "d", "w"]);
	});

	it("on a plane item: its left or right edge, the two made a strip", () => {
		const dropOn = vi.spyOn(dnd, "dropOn");
		feed(DESKS);
		draw(LONE_URL);
		const f = one('[data-pane="f"]');
		rect(f);
		drag(f, "dragover", PLANE_MIME, "", 20, 100);
		expect(one("[data-drop-region]").textContent).toBe("Open to the side");
		drag(f, "drop", PLANE_MIME, plane("z"), 20, 100);
		expect(dropOn).toHaveBeenCalledWith(
			{ kind: "plane", link: link("z") },
			{ kind: "onto", desk: ID, item: "lone01", edge: "left" },
		);
		const item = shownItem();
		expect(item.kind).toBe("strip");
		expect(shownLinks(item).map((l) => l.plane)).toEqual(["z", "f"]);
	});

	it("on a plane item: its middle stacks the two in one column", () => {
		const dropOn = vi.spyOn(dnd, "dropOn");
		feed(DESKS);
		draw(LONE_URL);
		const f = one('[data-pane="f"]');
		rect(f);
		const over = drag(f, "dragover", PLANE_MIME, "", 200, 20);
		expect(over.defaultPrevented).toBe(true);
		expect(one("[data-drop-region]").textContent).toBe("Place above");
		drag(f, "drop", PLANE_MIME, plane("z"), 200, 20);
		expect(dropOn).toHaveBeenCalledWith(
			{ kind: "plane", link: link("z") },
			{ kind: "onto", desk: ID, item: "lone01", edge: "top" },
		);
		const item = shownItem();
		expect(item.kind === "strip" && item.columns.length).toBe(1);
		expect(shownLinks(item).map((l) => l.plane)).toEqual(["z", "f"]);
	});

	it("on a plane item: the right edge for an item", () => {
		const dropOn = vi.spyOn(dnd, "dropOn");
		feed(DESKS);
		draw(LONE_URL);
		const f = one('[data-pane="f"]');
		rect(f);
		const payload = JSON.stringify({ desk: OTHER, item: "other2" });
		drag(f, "dragover", ITEM_MIME, "", 390, 100);
		drag(f, "drop", ITEM_MIME, payload, 390, 100);
		expect(dropOn).toHaveBeenCalledWith(
			{ kind: "item", desk: OTHER, item: "other2" },
			{ kind: "onto", desk: ID, item: "lone01", edge: "right" },
		);
	});

	it("on an empty desk: anywhere, the end of the desk, drawn as the whole desk", () => {
		const dropOn = vi.spyOn(dnd, "dropOn");
		feed(DESKS);
		draw(`/d/${EMPTY}`);
		const area = one(`[data-desk="${EMPTY}"]`);
		const over = drag(area.firstElementChild as Element, "dragover", PLANE_MIME, "", 5, 5);
		expect(over.defaultPrevented).toBe(true);
		expect(area.querySelector("span.bg-doc-drop")).not.toBeNull();
		expect(one("[data-drop-region]").textContent).toBe("Pin");
		drag(area, "drop", PLANE_MIME, plane("z"), 5, 5);
		expect(dropOn).toHaveBeenCalledWith(
			{ kind: "plane", link: link("z") },
			{ kind: "end", desk: EMPTY },
		);
		expect(window.location.pathname).toBe(`/d/${EMPTY}`);
		expect(area.querySelector("span.bg-doc-drop")).toBeNull();
	});

	it("in a strip: a plane it shows moves there, whatever dragged it", () => {
		feed(DESKS);
		draw(STRIP_URL);
		const c = one('[data-pane="c"]');
		rect(c);
		// A tree row's drag of a plane on screen: it moves as its pane would.
		dnd.writePlane({ setData() {} } as unknown as DataTransfer, "a");
		const over = drag(c, "dragover", PLANE_MIME, "", 380, 100);
		expect(over.defaultPrevented).toBe(true);
		expect(one("[data-drop-region]").textContent).toBe("New column");
		drag(c, "drop", PLANE_MIME, plane("a"), 380, 100);
		const item = shownItem();
		expect(shownLinks(item).filter((l) => l.plane === "a")).toHaveLength(1);
		const at = item.kind === "strip" ? [locate(item, "a"), locate(item, "c")] : [];
		expect(at[0]?.column).toBe((at[1]?.column ?? -9) + 1);
	});

	it("in a strip: a saved desk's row of a plane it shows is refused, the pane saying so", () => {
		const dropOn = vi.spyOn(dnd, "dropOn");
		const saved = {
			name: "Saved",
			items: [{ id: "saved1", kind: "plane" as const, original: link("a") }],
		};
		feed({ ...DESKS, [OTHER]: saved });
		draw(STRIP_URL);
		const c = one('[data-pane="c"]');
		rect(c);
		dnd.writeItem({ setData() {} } as unknown as DataTransfer, OTHER, "saved1");
		const over = drag(c, "dragover", ITEM_MIME, "", 380, 100);
		expect(over.defaultPrevented).toBe(false);
		const region = one("[data-drop-region]");
		expect(region.hasAttribute("data-refused")).toBe(true);
		expect(region.textContent).toBe("Already in this desk");
		drag(c, "drop", ITEM_MIME, JSON.stringify({ desk: OTHER, item: "saved1" }), 380, 100);
		expect(dropOn).not.toHaveBeenCalled();
	});

	describe("a plane link dragged from content", () => {
		it("on a plane item's side: the two made a strip, the link's params kept", () => {
			const dropOn = vi.spyOn(dnd, "dropOn");
			feed(DESKS);
			draw(LONE_URL);
			const payload = dragLink("/c/@z?k=v");
			const f = one('[data-pane="f"]');
			rect(f);
			const over = drag(f, "dragover", PLANE_MIME, "", 20, 100);
			expect(over.defaultPrevented).toBe(true);
			expect(one("[data-drop-region]").textContent).toBe("Open to the side");
			drag(f, "drop", PLANE_MIME, payload, 20, 100);
			expect(dropOn).toHaveBeenCalledWith(
				{ kind: "plane", link: link("z", { k: "v" }) },
				{ kind: "onto", desk: ID, item: "lone01", edge: "left" },
			);
			expect(shownLinks(shownItem())).toEqual([link("z", { k: "v" }), link("f", { run: "43" })]);
		});

		it("to a plane on screen: it moves, shown once", () => {
			feed(DESKS);
			draw(STRIP_URL);
			const payload = dragLink("/c/@a");
			const c = one('[data-pane="c"]');
			rect(c);
			expect(drag(c, "dragover", PLANE_MIME, "", 380, 100).defaultPrevented).toBe(true);
			expect(one("[data-drop-region]").textContent).toBe("New column");
			drag(c, "drop", PLANE_MIME, payload, 380, 100);
			const item = shownItem();
			expect(shownLinks(item).filter((l) => l.plane === "a")).toHaveLength(1);
			const at = item.kind === "strip" ? [locate(item, "a"), locate(item, "c")] : [];
			expect(at[0]?.column).toBe((at[1]?.column ?? -9) + 1);
		});

		it("on the stage's middle: full, a path url resolved by the drop", () => {
			feed(DESKS);
			draw(LONE_URL);
			const payload = dragLink("/c/Work/plan?k=v");
			expect(JSON.parse(payload)).toEqual({ href: "/c/Work/plan?k=v" });
			const f = one('[data-pane="f"]');
			(f.closest("[data-desk]") as HTMLElement).getBoundingClientRect = () =>
				({ left: 0, top: 0, width: 1000, height: 400 }) as DOMRect;
			drag(f, "dragover", PLANE_MIME, "", 500, 200);
			expect(one("[data-drop-region]").textContent).toBe("Open in full");
			act(() => router.setResolved("/c/Work/plan", "p9"));
			drag(f, "drop", PLANE_MIME, payload, 500, 200);
			expect(currentRoute()).toMatchObject({ kind: "solo", plane: "p9", params: { k: "v" } });
			expect(router.knownDesks()?.[ID]).toEqual(WORK);
		});
	});

	describe("the stage's middle: Open in full", () => {
		/** The stage's box, the drop host the middle is read against: 1000 by 400. */
		const stage = (pane: Element) => {
			const el = (pane.closest("[data-desk]") ?? pane.parentElement) as HTMLElement;
			el.getBoundingClientRect = () => ({ left: 0, top: 0, width: 1000, height: 400 }) as DOMRect;
			return el;
		};

		afterEach(() => {
			for (const id of getTrays().order) closeTrayPane(id);
		});

		it("in a strip: the plane goes full, its desk left saved", () => {
			feed(DESKS);
			draw(STRIP_URL);
			const c = one('[data-pane="c"]');
			stage(c);
			const payload = JSON.stringify({ desk: ID, item: "strip1", plane: "b" });
			const over = drag(c, "dragover", PANE_MIME, "", 500, 200);
			expect(over.defaultPrevented).toBe(true);
			expect(one("[data-drop-region]").textContent).toBe("Open in full");
			// Off the middle, the pane's own zones as ever.
			rect(c);
			drag(c, "dragover", PANE_MIME, "", 380, 100);
			expect(one("[data-drop-region]").textContent).toBe("New column");
			drag(c, "drop", PANE_MIME, payload, 500, 200);
			expect(currentRoute()).toMatchObject({ kind: "solo", plane: "b" });
			expect(router.knownDesks()?.[ID]).toEqual(WORK);
		});

		it("on a solo plane: another plane goes full", () => {
			feed(DESKS);
			draw("/c/@p_one");
			const p = one('[data-pane="p_one"]');
			stage(p);
			drag(p, "dragover", PLANE_MIME, "", 500, 200);
			expect(one("[data-drop-region]").textContent).toBe("Open in full");
			drag(p, "drop", PLANE_MIME, plane("z"), 500, 200);
			expect(currentRoute()).toMatchObject({ kind: "solo", plane: "z" });
		});

		it("on a plane item: a tray's plane goes full, its window closed", () => {
			feed(DESKS);
			trayPlane(link("t", { k: "v" }));
			draw(LONE_URL);
			const f = one('[data-pane="f"]');
			stage(f);
			dnd.writePlane({ setData() {} } as unknown as DataTransfer, trayLink("t"));
			drag(f, "dragover", PLANE_MIME, "", 500, 200);
			expect(one("[data-drop-region]").textContent).toBe("Open in full");
			drag(f, "drop", PLANE_MIME, JSON.stringify(link("t", { k: "v" })), 500, 200);
			expect(currentRoute()).toMatchObject({ kind: "solo", plane: "t", params: { k: "v" } });
			expect(inTray("t")).toBe(false);
		});

		it("takes no whole strip", () => {
			feed(DESKS);
			draw(LONE_URL);
			const f = one('[data-pane="f"]');
			stage(f);
			dnd.writeItem({ setData() {} } as unknown as DataTransfer, ID, "strip1");
			const over = drag(f, "dragover", ITEM_MIME, "", 500, 200);
			expect(over.defaultPrevented).toBe(false);
			expect(host.querySelector("[data-drop-region]")).toBeNull();
		});
	});

	it("on a solo plane: its left or right edge, a new desk of the two", () => {
		const dropOnSolo = vi.spyOn(dnd, "dropOnSolo");
		feed(DESKS);
		draw("/c/@p_one");
		const p = one('[data-pane="p_one"]');
		rect(p);
		const over = drag(p, "dragover", PLANE_MIME, "", 10, 100);
		expect(over.defaultPrevented).toBe(true);
		drag(p, "drop", PLANE_MIME, plane("z"), 10, 100);
		expect(dropOnSolo).toHaveBeenCalledWith(
			{ kind: "plane", link: link("z") },
			{ plane: "p_one", params: {} },
			"left",
		);
	});

	describe("a pane header's drag", () => {
		function start(header: HTMLElement) {
			const data: Record<string, string> = {};
			const event = new Event("dragstart", { bubbles: true });
			Object.assign(event, {
				dataTransfer: { effectAllowed: "none", setData: (m: string, v: string) => (data[m] = v) },
			});
			act(() => {
				header.dispatchEvent(event);
			});
			return data;
		}

		it("in a strip carries the pane, and offers no drop onto itself", () => {
			feed(DESKS);
			draw(STRIP_URL);
			const data = start(one('[data-pane-header="b"]'));
			expect(Object.keys(data)).toEqual([PANE_MIME]);
			expect(JSON.parse(data[PANE_MIME])).toEqual({ desk: ID, item: "strip1", plane: "b" });
			const b = one('[data-pane="b"]');
			rect(b);
			const over = drag(b, "dragover", PANE_MIME, "", 10, 100);
			expect(over.defaultPrevented).toBe(false);
			expect(host.querySelector("[data-drop-region]")).toBeNull();
		});

		it("on a plane item carries the item, and offers no drop onto itself", () => {
			feed(DESKS);
			draw(LONE_URL);
			const data = start(one('[data-pane-header="f"]'));
			expect(Object.keys(data)).toEqual([ITEM_MIME]);
			expect(JSON.parse(data[ITEM_MIME])).toEqual({ desk: ID, item: "lone01" });
			const f = one('[data-pane="f"]');
			rect(f);
			const over = drag(f, "dragover", ITEM_MIME, "", 10, 100);
			expect(over.defaultPrevented).toBe(false);
		});

		it("on a solo plane carries the plane with the params it shows", () => {
			feed(DESKS);
			draw("/c/@p_one?run=42");
			const data = start(one('[data-pane-header="p_one"]'));
			expect(Object.keys(data)).toEqual([PLANE_MIME]);
			expect(JSON.parse(data[PLANE_MIME])).toEqual(link("p_one", { run: "42" }));
		});
	});
});
