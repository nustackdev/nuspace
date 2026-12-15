// The PlaneRef, desktop's face, rendered as the slot hosts it: a node of
// wire type `Plane` the prog paints (protocol 3), drawn through `NodeView`.
// Its categories turn on through their switches and their combinations: the
// arrangement off takes the drag and the inserts (the chip turns into the
// menu icon, one end line stays for an append), add off takes every line,
// remove off takes delete; View's gutter shows or hides the run-off. A
// protocol this build cannot read draws the fallback. Under List a keyboard
// move is one SpaceRef move anchored on its neighbour and an add a SpaceRef
// create; under Layout an add is `membership.add` to the prog and its
// `membership.added` command lands the new cell.

import { OPS, type TreeFrame } from "@nustackdev/ui-core";
import { NodeView, register, TooltipProvider, tree, unbatch } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { slotPath, uiPath } from "../../slot/address";
import { mountSpace, spaceOp } from "../../space/testing";
import { PlaneRef } from "./PlaneRef";
import { PLANE_REF, planeEntry } from "./ref";
import { readEditor } from "./state";
import { ARRANGEMENT, MEMBERSHIP, VIEW } from "./wire";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
globalThis.ResizeObserver ??= class {
	observe() {}
	unobserve() {}
	disconnect() {}
} as unknown as typeof ResizeObserver;
Element.prototype.scrollIntoView = () => {};

register(PLANE_REF, planeEntry(PlaneRef));

/** Renders of each cell's body (`ProgramCell`), which its frame renders whenever it does. */
const renders = vi.hoisted(() => new Map<string, number>());

vi.mock("../../cellframe/Program", async (load) => {
	const real = await load<typeof import("../../cellframe/Program")>();
	return {
		...real,
		ProgramCell: (props: Parameters<typeof real.ProgramCell>[0]) => {
			const id = props.uiPath.at(-1) ?? "";
			renders.set(id, (renders.get(id) ?? 0) + 1);
			return real.ProgramCell(props);
		},
	};
});

const SHELL = ["shell"];
const PATH = uiPath(SHELL, "p1", "", "p1");
const SLOT = slotPath(SHELL, "p1");

let host: HTMLDivElement;
let root: Root;
let sent: TreeFrame[] = [];

/** The events sent, `slot.shown` left out, as `[event, fields]`. */
const events = () =>
	unbatch(sent)
		.filter((f) => f.op === OPS.notify)
		.map((f) => {
			const { event, ...fields } = f.payload as Record<string, unknown>;
			return [event, fields];
		})
		.filter(([event]) => event !== "slot.shown");

/** Feed cells `ids` to the space store, as the device does for shown ids. */
function feed(...ids: string[]) {
	act(() =>
		spaceOp("set_nodes", {
			nodes: ids.map((id) => ({
				id,
				kind: "cell",
				name: id,
				parent: "p1",
				source: "",
				draws: false,
			})),
		}),
	);
}

/** A List's ids, sent by change rather than as a prop. */
const LISTED = "~listed";

/** The prog paints its PlaneRef with `props` (a List's ids as its commands), and the slot draws it. */
function paint(props: Record<string, unknown>) {
	act(() => {
		const { [LISTED]: listed, ...rest } = props;
		tree.write(
			PATH.map((s, i) => [s, i === PATH.length - 1 ? PLANE_REF : null]),
			{ protocol: 3, ...rest },
		);
		if (Array.isArray(listed)) {
			tree.dispatch({ op: ARRANGEMENT.clear, ref: PATH, payload: {} });
			tree.dispatch({ op: ARRANGEMENT.insert, ref: PATH, payload: { ids: listed, after: "" } });
		}
		root.render(
			<TooltipProvider>
				<NodeView path={PATH} />
			</TooltipProvider>,
		);
	});
}

const endLine = () => host.querySelector<HTMLInputElement>("input[aria-label='New cell']");
const grip = (id: string) => host.querySelector(`[data-cell="${id}"] [data-cell-grip]`);
const press = (el: Element, key: string, init: KeyboardEventInit = {}) =>
	act(() => {
		el.dispatchEvent(
			new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true, ...init }),
		);
	});
/** A plane's props: an arrangement with every switch on, then `more` over them. */
function on(kind: "list" | "layout", ids: string[], more: Record<string, unknown> = {}) {
	return {
		[ARRANGEMENT.kind]: kind,
		[ARRANGEMENT.enabled]: true,
		...(kind === "list"
			? { [LISTED]: ids }
			: { [ARRANGEMENT.rows]: ids.map((cell) => ({ kind: "cell", cell })) }),
		[MEMBERSHIP.addEnabled]: true,
		[MEMBERSHIP.removeEnabled]: true,
		...more,
	};
}

const plane = () => host.querySelector(`[data-layout-plane="p1"]`) as HTMLElement;

beforeEach(() => {
	sent = [];
	mountSpace();
	tree.write([[SHELL[0]], ["slots"], ["p1", "SlotRef"]], {});
	tree.setSender((f) => sent.push(f));
	tree.setWatchAll(true);
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
	tree.remove(SHELL);
	tree.remove(["space"]);
	tree.setSender(null);
	tree.setWatchAll(false);
});

describe("the protocol", () => {
	it("draws the protocol fallback for a major this build does not read", () => {
		paint({ protocol: 1, ...on("layout", []) });
		expect(host.querySelector("[data-fallback='protocol']")).not.toBeNull();
		expect(plane()).toBeNull();
	});

	it("draws the cells for protocol 3, each in its frame", () => {
		feed("a", "b");
		paint(on("list", ["a", "b"]));
		expect(
			[...host.querySelectorAll("[data-frame]")].map((f) => f.getAttribute("data-cell")),
		).toEqual(["a", "b"]);
	});
});

describe("the switches and their combinations", () => {
	const chip = (id: string) => grip(id)?.getAttribute("aria-label");
	const adds = () => host.querySelectorAll("[data-cell-add]").length;
	const menuItem = (name: string) =>
		[...document.querySelectorAll("[role='menuitem']")].find((e) => e.textContent?.includes(name));

	it("every switch on: the end line, a + per cell, the drag", () => {
		feed("a", "b");
		paint(on("layout", ["a", "b"]));
		expect(endLine()).not.toBeNull();
		expect(adds()).toBe(2);
		expect(chip("a")).toBe("Drag to reorder, click for options");
	});

	it("arrangement off: no drag, the chip is the menu icon, only the end line adds", () => {
		feed("a", "b");
		paint(on("layout", ["a", "b"], { [ARRANGEMENT.enabled]: false }));
		expect(chip("a")).toBe("Cell options");
		expect(grip("a")?.classList.contains("cursor-grab")).toBe(false);
		expect(endLine()).not.toBeNull();
		expect(adds()).toBe(0);
	});

	it("arrangement off: no keyboard move", () => {
		feed("a", "b");
		paint(on("list", ["a", "b"], { [ARRANGEMENT.enabled]: false }));
		act(() =>
			tree.setProps(SLOT, { local: { ...readEditor(SLOT), selected: ["b"], anchor: "b" } }),
		);
		press(plane(), "ArrowUp", { metaKey: true });
		expect(events()).toEqual([]);
	});

	it("add off: no line and no +, the drag stays", () => {
		feed("a");
		paint(on("layout", ["a"], { [MEMBERSHIP.addEnabled]: false }));
		expect(endLine()).toBeNull();
		expect(adds()).toBe(0);
		expect(chip("a")).toBe("Drag to reorder, click for options");
	});

	it("remove off: no delete in the menu, nor from the keys", () => {
		feed("a");
		paint(on("layout", ["a"], { [MEMBERSHIP.removeEnabled]: false }));
		press(grip("a") as Element, "Enter");
		expect(menuItem("Restart cell")).toBeDefined();
		expect(menuItem("Delete")).toBeUndefined();
		press(document.activeElement ?? plane(), "Escape");
		act(() =>
			tree.setProps(SLOT, { local: { ...readEditor(SLOT), selected: ["a"], anchor: "a" } }),
		);
		press(plane(), "Backspace");
		expect(events().filter(([e]) => e === "remove")).toEqual([]);
	});

	it("no arrangement: the plane only runs, nothing to add", () => {
		paint({ [MEMBERSHIP.addEnabled]: true });
		expect(endLine()).toBeNull();
	});

	it("shows the bottom gutter while View keeps it", () => {
		feed("a");
		paint(on("list", ["a"]));
		expect(host.querySelector("[data-plane-gutter]")).not.toBeNull();
		paint(on("list", ["a"], { [VIEW.gutter]: false }));
		expect(host.querySelector("[data-plane-gutter]")).toBeNull();
	});
});

describe("under List", () => {
	it("moves the selected cell with the keyboard as one SpaceRef move anchored on its neighbour", () => {
		feed("a", "b", "c");
		paint(on("list", ["a", "b", "c"]));
		act(() =>
			tree.setProps(SLOT, { local: { ...readEditor(SLOT), selected: ["c"], anchor: "c" } }),
		);
		press(plane(), "ArrowUp", { metaKey: true });
		expect(events()).toEqual([["move", { parent: "p1", id: "c", after: "a" }]]);
	});

	it("adds through SpaceRef create, anchored after the line's cell", () => {
		feed("a", "b");
		paint(on("list", ["a", "b"]));
		const line = endLine() as HTMLInputElement;
		press(line, "/");
		press(line, "Enter");
		expect(events()).toEqual([
			["create", { token: expect.any(String), parent: "p1", kind: "cell", after: "b" }],
		]);
	});
});

describe("under Layout", () => {
	it("adds through membership.add, and the membership.added command lands the new cell", () => {
		feed("a");
		paint(on("layout", ["a"]));
		const line = endLine() as HTMLInputElement;
		press(line, "/");
		press(line, "Enter");
		const [event, fields] = events()[0] as [string, Record<string, unknown>];
		expect(event).toBe(MEMBERSHIP.add);
		const token = fields.token as string;
		expect(fields.at).toEqual([
			{ kind: "cell", cell: "a" },
			{ kind: "cell", cell: token },
		]);
		act(() =>
			tree.dispatch({ op: MEMBERSHIP.added, ref: PATH, payload: { token, id: "n1", name: "n1" } }),
		);
		feed("n1");
		paint(on("layout", ["a", "n1"]));
		// An empty program lands with its source open.
		expect(readEditor(SLOT).editing).toEqual(["n1"]);
	});
});

describe("a List's cells, by change", () => {
	const drawnIds = () =>
		[...host.querySelectorAll("[data-frame]")].map((f) => f.getAttribute("data-cell"));
	const command = (op: string, payload: unknown, id?: string) =>
		act(() => tree.dispatch({ op, ref: PATH, payload, id }));

	it("puts ids in after an anchor, moves one held, lets ids go and clears", () => {
		feed("a", "b", "c", "d");
		paint(on("list", ["a", "b"]));
		command(ARRANGEMENT.insert, { ids: ["c"], after: "a" });
		expect(drawnIds()).toEqual(["a", "c", "b"]);
		command(ARRANGEMENT.insert, { ids: ["a"], after: "b" });
		expect(drawnIds()).toEqual(["c", "b", "a"]);
		command(ARRANGEMENT.remove, { ids: ["b", "zz"] });
		expect(drawnIds()).toEqual(["c", "a"]);
		command(ARRANGEMENT.clear, {});
		expect(drawnIds()).toEqual([]);
	});

	it("renders only the cell an insert puts in", () => {
		paint(on("list", ["a", "b", "c"]));
		feed("a", "b", "c");
		renders.clear();
		command(ARRANGEMENT.insert, { ids: ["d"], after: "b" });
		feed("d");
		expect(drawnIds()).toEqual(["a", "b", "d", "c"]);
		expect([...renders.keys()]).toEqual(["d"]);
	});

	it("refuses an insert after an id it does not hold, and changes nothing", () => {
		feed("a", "b");
		paint(on("list", ["a"]));
		sent = [];
		command(ARRANGEMENT.insert, { ids: ["b"], after: "zz" }, "f1");
		expect(drawnIds()).toEqual(["a"]);
		expect(sent).toEqual([
			expect.objectContaining({
				op: "error",
				ref: PATH,
				id: "f1",
				payload: expect.objectContaining({ code: "payload_invalid" }),
			}),
		]);
	});
});
