// The PlaneRef composing its List from its props, one kit piece per prop,
// rendered as a slot hosts it (NodeView under the slot's host, its scroller
// a real element), with the kit's scroll pieces watched:
//
//   viewport.virtualize.enabled  through the kit's WindowedList, else plainly
//   arrangement.lazy.enabled     the edge loader on; its ask goes out as
//                                `arrangement.near_edge {edge}`
//   viewport.follow bottom       a List's anchor in bottom mode, pinned; a
//                                Layout's own follow on the scroller
//   viewport.scroll_to           a windowed List's through `scrollToKey`
//
// A Layout gets none of the List's pieces.

import { OPS, type TreeFrame } from "@nustackdev/ui-core";
import {
	type EdgeLoaderOptions,
	ITEM_KEY_ATTR,
	NodeView,
	register,
	type ScrollAnchorOptions,
	type ScrollToKeyOptions,
	TooltipProvider,
	tree,
	unbatch,
	type WindowedListProps,
} from "@nustackdev/ui-kit";
import { act, useImperativeHandle } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { uiPath } from "../../slot/address";
import { type SlotHost, SlotHostContext } from "../../slot/host";
import { mountSpace, spaceOp } from "../../space/testing";
import { PlaneRef } from "./PlaneRef";
import { PLANE_REF, planeEntry } from "./ref";
import { ARRANGEMENT, MEMBERSHIP, VIEWPORT } from "./wire";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
globalThis.ResizeObserver ??= class {
	observe() {}
	unobserve() {}
	disconnect() {}
} as unknown as typeof ResizeObserver;
Element.prototype.scrollIntoView = () => {};

/** What the PlaneRef handed the kit's scroll pieces. */
const kit = vi.hoisted(() => ({
	anchor: [] as ScrollAnchorOptions[],
	pins: 0,
	edge: [] as EdgeLoaderOptions[],
	windowed: 0,
	toKey: [] as [string, ScrollToKeyOptions | undefined][],
}));

vi.mock("@nustackdev/ui-kit", async (load) => {
	const real = await load<typeof import("@nustackdev/ui-kit")>();
	return {
		...real,
		useScrollAnchor: (_scroller: HTMLElement | null, options: ScrollAnchorOptions = {}) => {
			kit.anchor.push(options);
			return {
				pinned: false,
				correct: noop,
				pin: pin,
			};
		},
		useEdgeLoader: (_scroller: HTMLElement | null, options: EdgeLoaderOptions) => {
			kit.edge.push(options);
			return { pending: { start: false, end: false } };
		},
		// The real list, its handle watched.
		WindowedList: ({ handle, ...props }: WindowedListProps<string>) => {
			kit.windowed++;
			useImperativeHandle(
				handle,
				() => ({
					scrollToKey: (key, options) => {
						kit.toKey.push([String(key), options]);
						return props.keys.includes(String(key));
					},
				}),
				[props.keys],
			);
			return real.WindowedList(props);
		},
	};
});
function noop() {}
function pin() {
	kit.pins++;
}

register(PLANE_REF, planeEntry(PlaneRef));

const SHELL = ["shell"];
const PATH = uiPath(SHELL, "p1", "", "p1");

let host: HTMLDivElement;
let root: Root;
let scroller: HTMLDivElement;
let scrollTop = 0;
let sent: TreeFrame[] = [];

const events = () =>
	unbatch(sent)
		.filter((f) => f.op === OPS.notify)
		.map((f) => {
			const { event, ...fields } = f.payload as Record<string, unknown>;
			return [event, fields];
		})
		.filter(([event]) => event !== "slot.shown");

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

/** The prog paints a List of `ids` (or a Layout of them) with `more` props, and the slot draws it. */
function paint(kind: "list" | "layout", ids: string[], more: Record<string, unknown> = {}) {
	feed(...ids);
	act(() => {
		tree.write(
			PATH.map((s, i) => [s, i === PATH.length - 1 ? PLANE_REF : null]),
			{
				protocol: 3,
				[ARRANGEMENT.kind]: kind,
				[ARRANGEMENT.enabled]: true,
				[MEMBERSHIP.addEnabled]: true,
				...(kind === "layout"
					? { [ARRANGEMENT.rows]: ids.map((cell) => ({ kind: "cell", cell })) }
					: {}),
				...more,
			},
		);
		if (kind === "list") {
			tree.dispatch({ op: ARRANGEMENT.clear, ref: PATH, payload: {} });
			tree.dispatch({ op: ARRANGEMENT.insert, ref: PATH, payload: { ids, after: "" } });
		}
	});
	const slot: SlotHost = {
		focused: false,
		active: true,
		viewport: { current: scroller },
		handle: { current: null },
	};
	act(() =>
		root.render(
			<TooltipProvider>
				<SlotHostContext.Provider value={slot}>
					<NodeView path={PATH} />
				</SlotHostContext.Provider>
			</TooltipProvider>,
		),
	);
}

function command(op: string, payload: Record<string, unknown>) {
	act(() => tree.dispatch({ op, ref: PATH, payload }));
}

const list = () => host.querySelector<HTMLElement>("[data-plane-list]");
const marked = () =>
	[...host.querySelectorAll<HTMLElement>(`[data-plane-list] [${ITEM_KEY_ATTR}]`)].map((el) =>
		el.getAttribute(ITEM_KEY_ATTR),
	);

beforeEach(() => {
	kit.anchor = [];
	kit.pins = 0;
	kit.edge = [];
	kit.windowed = 0;
	kit.toKey = [];
	sent = [];
	scrollTop = 0;
	mountSpace();
	tree.write([[SHELL[0]], ["slots"], ["p1", "SlotRef"]], {});
	tree.setSender((f) => sent.push(f));
	tree.setWatchAll(true);
	scroller = document.createElement("div");
	Object.defineProperty(scroller, "scrollHeight", { configurable: true, get: () => 500 });
	Object.defineProperty(scroller, "clientHeight", { configurable: true, get: () => 100 });
	Object.defineProperty(scroller, "scrollTop", {
		configurable: true,
		get: () => scrollTop,
		set: (v: number) => {
			scrollTop = Math.max(0, Math.min(v, 400));
		},
	});
	host = document.createElement("div");
	scroller.append(host);
	document.body.append(scroller);
	root = createRoot(host);
});

afterEach(() => {
	act(() => root.unmount());
	scroller.remove();
	tree.remove(SHELL);
	tree.remove(["space"]);
	tree.setSender(null);
	tree.setWatchAll(false);
});

describe("viewport.virtualize.enabled", () => {
	it("off: a List draws every cell plainly, each item marked", () => {
		paint("list", ["a", "b", "c"]);
		expect(list()).not.toBeNull();
		expect(kit.windowed).toBe(0);
		expect(marked()).toEqual(["a", "b", "c"]);
	});

	it("on: a List draws through the kit's WindowedList", () => {
		paint("list", ["a", "b", "c"], { [VIEWPORT.virtualizeEnabled]: true });
		expect(kit.windowed).toBeGreaterThan(0);
		expect(host.querySelector("[data-slot=windowed-list]")).not.toBeNull();
		expect(host.querySelectorAll("[data-cell]").length).toBeGreaterThan(0);
	});

	it("a Layout has no List, whatever the switch says", () => {
		paint("layout", ["a", "b"], { [VIEWPORT.virtualizeEnabled]: true });
		expect(list()).toBeNull();
		expect(kit.windowed).toBe(0);
		expect(kit.anchor).toEqual([]);
		expect(kit.edge).toEqual([]);
		expect(host.querySelectorAll("[data-frame]")).toHaveLength(2);
	});
});

describe("arrangement.lazy.enabled", () => {
	it("off: the edge loader is off", () => {
		paint("list", ["a", "b"]);
		expect(kit.edge.at(-1)?.enabled).toBe(false);
	});

	it("on: the edge loader is keyed by the List's ends and its ask goes out as near_edge", () => {
		paint("list", ["a", "b"], { [ARRANGEMENT.lazyEnabled]: true });
		const options = kit.edge.at(-1);
		expect(options).toMatchObject({ enabled: true, startKey: "a", endKey: "b" });
		act(() => options?.onNearEdge("start"));
		act(() => options?.onNearEdge("end"));
		expect(events()).toEqual([
			[ARRANGEMENT.nearEdge, { edge: "start" }],
			[ARRANGEMENT.nearEdge, { edge: "end" }],
		]);
	});

	it("a batch landing at the start moves the start key", () => {
		paint("list", ["b", "c"], { [ARRANGEMENT.lazyEnabled]: true });
		act(() =>
			tree.dispatch({ op: ARRANGEMENT.insert, ref: PATH, payload: { ids: ["a"], after: "" } }),
		);
		expect(kit.edge.at(-1)).toMatchObject({ startKey: "a", endKey: "c" });
	});
});

describe("viewport.follow", () => {
	it("a List follows through its anchor's bottom mode, pinned once", () => {
		paint("list", ["a"]);
		expect(kit.anchor.at(-1)?.bottom).toBe(false);
		command(VIEWPORT.follow, { mode: "bottom" });
		expect(kit.anchor.at(-1)?.bottom).toBe(true);
		expect(kit.pins).toBe(1);
		// The Layout's follow stays off: only the anchor moves a List.
		expect(scrollTop).toBe(0);
	});

	it("a Layout follows on the scroller itself", () => {
		paint("layout", ["a"]);
		command(VIEWPORT.follow, { mode: "bottom" });
		expect(scrollTop).toBe(400);
		expect(kit.pins).toBe(0);
	});
});

describe("viewport.scroll_to", () => {
	it("a windowed List goes to a cell through scrollToKey, at its start", () => {
		paint("list", ["a", "b", "c"], { [VIEWPORT.virtualizeEnabled]: true });
		command(VIEWPORT.scrollTo, { to: "cell", cell: "b", seq: "s1", smooth: true });
		expect(kit.toKey).toEqual([["b", { align: "start", smooth: true }]]);
	});

	it("a windowed List goes to the bottom as its last cell at the end", () => {
		paint("list", ["a", "b", "c"], { [VIEWPORT.virtualizeEnabled]: true });
		command(VIEWPORT.scrollTo, { to: "bottom", seq: "s1" });
		expect(kit.toKey).toEqual([["c", { align: "end", smooth: false }]]);
	});

	it("a plain List goes by the drawn cells, never through a list", () => {
		paint("list", ["a", "b"]);
		command(VIEWPORT.scrollTo, { to: "bottom", seq: "s1" });
		expect(scrollTop).toBe(400);
		expect(kit.toKey).toEqual([]);
	});
});
