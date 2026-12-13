// The PlaneRef, desktop's face, rendered as the slot hosts it: a node of
// wire type `Plane` the prog paints, drawn through `NodeView`. Its mixins
// turn on with `caps` and the lock (`editable`) turns every editing part off
// while the mixins stay; a protocol this build cannot read draws the
// fallback. Under List a keyboard move is one SpaceRef move anchored on its
// neighbour and an add a SpaceRef create; under Layout an add goes to the
// prog and its `created` command lands the new cell. A List window draws its more lines.

import { OPS, type TreeFrame } from "@nustackdev/ui-core";
import { NodeView, register, TooltipProvider, tree, unbatch } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { slotPath, uiPath } from "../slot/address";
import { mountSpace, spaceOp } from "../space/testing";
import { PlaneRef } from "./PlaneRef";
import { PLANE_REF, planeEntry } from "./ref";
import { readEditor } from "./state";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
globalThis.ResizeObserver ??= class {
	observe() {}
	unobserve() {}
	disconnect() {}
} as unknown as typeof ResizeObserver;
Element.prototype.scrollIntoView = () => {};

register(PLANE_REF, planeEntry(PlaneRef));

const SHELL = ["shell"];
const PATH = uiPath(SHELL, "p1", "p1");
const SLOT = slotPath(SHELL, "p1");

let host: HTMLDivElement;
let root: Root;
let sent: TreeFrame[] = [];

/** The events sent, `shown` left out, as `[event, fields]`. */
const events = () =>
	unbatch(sent)
		.filter((f) => f.op === OPS.notify)
		.map((f) => {
			const { event, ...fields } = f.payload as Record<string, unknown>;
			return [event, fields];
		})
		.filter(([event]) => event !== "shown");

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

/** The prog paints its PlaneRef with `props`, and the slot draws it. */
function paint(props: Record<string, unknown>) {
	act(() => {
		tree.getState().write(
			PATH.map((s, i) => [s, i === PATH.length - 1 ? PLANE_REF : null]),
			{ protocol: 1, ...props },
		);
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
const plane = () => host.querySelector(`[data-layout-plane="p1"]`) as HTMLElement;

beforeEach(() => {
	sent = [];
	mountSpace();
	tree.getState().write([[SHELL[0]], ["slots"], ["p1", "SlotRef"]], {});
	tree.getState().setSender((f) => sent.push(f));
	tree.getState().setWatchAll(true);
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
	tree.getState().remove(SHELL);
	tree.getState().remove(["space"]);
	tree.getState().setSender(null);
	tree.getState().setWatchAll(false);
});

describe("the protocol", () => {
	it("draws the protocol fallback for a major this build does not read", () => {
		paint({ protocol: 2, caps: ["layout"], cells: [] });
		expect(host.querySelector("[data-fallback='protocol']")).not.toBeNull();
		expect(plane()).toBeNull();
	});

	it("draws the cells for protocol 1, each in its frame", () => {
		feed("a", "b");
		paint({ caps: ["list"], cells: ["a", "b"] });
		expect(
			[...host.querySelectorAll("[data-frame]")].map((f) => f.getAttribute("data-cell")),
		).toEqual(["a", "b"]);
	});
});

describe("caps and the lock", () => {
	const dragLabel = (id: string) => grip(id)?.getAttribute("aria-label");

	it("with Edit and an arrangement, offers the end line and the drag", () => {
		feed("a");
		paint({ caps: ["layout", "edit"], editable: true, layout: [{ kind: "cell", cell: "a" }] });
		expect(endLine()).not.toBeNull();
		expect(dragLabel("a")).toBe("Drag to reorder, click for options");
	});

	it("without Edit, offers no line and no add, only the arrangement's drag", () => {
		feed("a");
		paint({ caps: ["layout"], editable: true, layout: [{ kind: "cell", cell: "a" }] });
		expect(endLine()).toBeNull();
		expect(host.querySelector("[data-cell-add]")).toBeNull();
	});

	it("locked, offers nothing that writes, whatever the caps", () => {
		feed("a");
		paint({ caps: ["layout", "edit"], editable: false, layout: [{ kind: "cell", cell: "a" }] });
		expect(endLine()).toBeNull();
		expect(dragLabel("a")).toBe("Cell options");
	});

	it("draws a List window's more line at each end that runs on", () => {
		feed("a");
		const lines = () =>
			[...host.querySelectorAll("[data-more]")].map((e) => e.getAttribute("data-more"));
		paint({ caps: ["list"], cells: ["a"], more_before: true, more_after: false });
		expect(lines()).toEqual(["before"]);
		paint({ caps: ["list"], cells: ["a"], more_before: true, more_after: true });
		expect(lines()).toEqual(["before", "after"]);
		paint({ caps: ["list"], cells: ["a"], more_before: false, more_after: false });
		expect(lines()).toEqual([]);
	});
});

describe("under List", () => {
	it("moves the selected cell with the keyboard as one SpaceRef move anchored on its neighbour", () => {
		feed("a", "b", "c");
		paint({ caps: ["list", "edit"], editable: true, cells: ["a", "b", "c"] });
		act(() =>
			tree
				.getState()
				.setProps(SLOT, { local: { ...readEditor(SLOT), selected: ["c"], anchor: "c" } }),
		);
		press(plane(), "ArrowUp", { metaKey: true });
		expect(events()).toEqual([["move", { parent: "p1", id: "c", after: "a" }]]);
	});

	it("adds through SpaceRef create, after the line's cell", () => {
		feed("a", "b");
		paint({ caps: ["list", "edit"], editable: true, cells: ["a", "b"] });
		const line = endLine() as HTMLInputElement;
		press(line, "/");
		press(line, "Enter");
		expect(events()).toEqual([
			["create", { token: expect.any(String), parent: "p1", kind: "cell", after: "b" }],
		]);
	});
});

describe("under Layout", () => {
	it("adds through the prog, and its created command lands the new cell", () => {
		feed("a");
		paint({ caps: ["layout", "edit"], editable: true, layout: [{ kind: "cell", cell: "a" }] });
		const line = endLine() as HTMLInputElement;
		press(line, "/");
		press(line, "Enter");
		const [event, fields] = events()[0] as [string, Record<string, unknown>];
		expect(event).toBe("add");
		const token = fields.token as string;
		expect(fields.at).toEqual([
			{ kind: "cell", cell: "a" },
			{ kind: "cell", cell: token },
		]);
		act(() =>
			tree
				.getState()
				.dispatch({ op: "created", ref: PATH, payload: { token, id: "n1", name: "n1" } }),
		);
		feed("n1");
		paint({
			caps: ["layout", "edit"],
			editable: true,
			layout: [
				{ kind: "cell", cell: "a" },
				{ kind: "cell", cell: "n1" },
			],
		});
		// An empty program lands with its source open.
		expect(readEditor(SLOT).editing).toEqual(["n1"]);
	});
});
