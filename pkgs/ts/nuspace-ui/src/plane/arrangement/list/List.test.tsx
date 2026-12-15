// A List composed from its props, one kit piece per prop, with the kit's
// hooks watched: drawn plainly (every cell, each item marked with its key)
// or through the kit's WindowedList (its item boxes marked, the items not,
// the rows of every cell kept); the scroll anchor always on the slot's
// scroller over the plane's content, in bottom mode while following and
// pinned as following starts, its `correct` the windowed list's `onLayout`;
// the edge loader on while lazy, keyed by the first and last cell. Outside a
// slot the List scrolls with the page and the hooks are inert.

import {
	type EdgeLoaderOptions,
	ITEM_KEY_ATTR,
	type ScrollAnchorOptions,
	type WindowedListHandle,
	type WindowedListProps,
} from "@nustackdev/ui-kit";
import { act, createRef, type RefObject, useRef } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { type SlotHost, SlotHostContext } from "../../../slot/host";
import type { Follow } from "../../base/ref";
import { List, type ListSettings } from "./List";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
globalThis.ResizeObserver ??= class {
	observe() {}
	unobserve() {}
	disconnect() {}
} as unknown as typeof ResizeObserver;

/** What the List handed the kit, last render. */
const kit = vi.hoisted(() => ({
	anchor: [] as [HTMLElement | null, ScrollAnchorOptions | undefined][],
	edge: [] as [HTMLElement | null, EdgeLoaderOptions][],
	list: null as WindowedListProps<string> | null,
	pins: 0,
	correct: () => {},
}));

vi.mock("@nustackdev/ui-kit", async (load) => {
	const real = await load<typeof import("@nustackdev/ui-kit")>();
	return {
		...real,
		useScrollAnchor: (scroller: HTMLElement | null, options?: ScrollAnchorOptions) => {
			kit.anchor.push([scroller, options]);
			return { pinned: false, correct: kit.correct, pin: pinOnce };
		},
		useEdgeLoader: (scroller: HTMLElement | null, options: EdgeLoaderOptions) => {
			kit.edge.push([scroller, options]);
			return { pending: { start: false, end: false } };
		},
		WindowedList: (props: WindowedListProps<string>) => {
			kit.list = props;
			return real.WindowedList(props);
		},
	};
});
function pinOnce() {
	kit.pins++;
}

const kept = vi.hoisted(() => ({ ids: [] as string[] }));
vi.mock("../../../space/store", () => ({
	keepRow: (id: string) => {
		kept.ids.push(id);
		return () => {
			kept.ids = kept.ids.filter((k) => k !== id);
		};
	},
}));

let host: HTMLDivElement;
let root: Root;
let scroller: HTMLDivElement;
const handle = createRef<WindowedListHandle | null>() as RefObject<WindowedListHandle | null>;
const onNearEdge = vi.fn();

function settings(more: Partial<ListSettings> = {}): ListSettings {
	return { virtualize: false, lazy: false, follow: "none", onNearEdge, handle, ...more };
}

/** The plane's content element, as the PlaneRef holds it, with the List inside. */
function Plane({ ids, list }: { ids: string[]; list: ListSettings }) {
	const content = useRef<HTMLDivElement | null>(null);
	return (
		<div ref={content} data-content="">
			<List {...list} ids={ids} content={content}>
				{(id) => <span data-cell={id}>{id}</span>}
			</List>
		</div>
	);
}

/** A slot whose scroller is `scroller`, hosting the plane; `slot` false: no slot at all. */
function draw(ids: string[], list: ListSettings, slot = true) {
	const at: SlotHost = {
		focused: false,
		active: true,
		viewport: { current: scroller },
		handle: { current: null },
	};
	act(() =>
		root.render(
			slot ? (
				<SlotHostContext.Provider value={at}>
					<Plane ids={ids} list={list} />
				</SlotHostContext.Provider>
			) : (
				<Plane ids={ids} list={list} />
			),
		),
	);
}

const content = () => host.querySelector<HTMLElement>("[data-content]");
const items = () => [...host.querySelectorAll<HTMLElement>("[data-list-item]")];
const cells = () =>
	[...host.querySelectorAll<HTMLElement>("[data-cell]")].map((c) => c.dataset.cell);
const lastAnchor = () => kit.anchor.at(-1) ?? [null, undefined];
const lastEdge = () => kit.edge.at(-1)?.[1];

beforeEach(() => {
	kit.anchor = [];
	kit.edge = [];
	kit.list = null;
	kit.pins = 0;
	kept.ids = [];
	onNearEdge.mockReset();
	scroller = document.createElement("div");
	host = document.createElement("div");
	scroller.append(host);
	document.body.append(scroller);
	root = createRoot(host);
});

afterEach(() => {
	act(() => root.unmount());
	scroller.remove();
});

describe("drawn plainly", () => {
	it("draws every cell in order, each item marked with its key", () => {
		draw(["a", "b", "c"], settings());
		expect(cells()).toEqual(["a", "b", "c"]);
		expect(items().map((el) => el.getAttribute(ITEM_KEY_ATTR))).toEqual(["a", "b", "c"]);
		expect(host.querySelector("[data-slot=windowed-list]")).toBeNull();
		expect(kit.list).toBeNull();
	});

	it("holds the air between cells inside every item but the first", () => {
		draw(["a", "b", "c"], settings());
		expect(items().map((el) => el.className.includes("pt-doc-cell-gap"))).toEqual([
			false,
			true,
			true,
		]);
	});

	it("holds no air when not spaced", () => {
		const content = { current: null };
		act(() =>
			root.render(
				<List {...settings()} ids={["a", "b"]} content={content} spaced={false}>
					{(id) => <span data-cell={id} />}
				</List>,
			),
		);
		expect(items().some((el) => el.className.includes("pt-doc-cell-gap"))).toBe(false);
	});

	it("follows the ids as they land, move and leave", () => {
		draw(["b", "c"], settings());
		draw(["a", "b", "c", "d"], settings());
		expect(cells()).toEqual(["a", "b", "c", "d"]);
		draw(["d", "a"], settings());
		expect(cells()).toEqual(["d", "a"]);
		draw([], settings());
		expect(items()).toEqual([]);
	});

	it("keeps no rows: every cell is drawn and shown", () => {
		draw(["a", "b"], settings());
		expect(kept.ids).toEqual([]);
	});
});

describe("drawn through the kit's WindowedList", () => {
	it("hands the list its keys, the slot's scroller and the plane's sizes", () => {
		draw(["a", "b", "c"], settings({ virtualize: true }));
		expect(kit.list?.keys).toEqual(["a", "b", "c"]);
		expect(kit.list?.scroller).toBe(scroller);
		expect(kit.list?.estimate).toBeGreaterThan(0);
		expect(kit.list?.overscan).toBeGreaterThan(0);
		expect(kit.list?.handle).toBe(handle);
	});

	it("marks the list's item boxes, never its own items", () => {
		draw(["a", "b", "c"], settings({ virtualize: true }));
		const boxes = [...host.querySelectorAll<HTMLElement>("[data-slot=windowed-item]")];
		expect(boxes.length).toBeGreaterThan(0);
		for (const box of boxes) {
			const item = box.querySelector<HTMLElement>("[data-list-item]");
			expect(item?.hasAttribute(ITEM_KEY_ATTR)).toBe(false);
			expect(item?.querySelector("[data-cell]")?.getAttribute("data-cell")).toBe(
				box.getAttribute(ITEM_KEY_ATTR),
			);
		}
		// The ones mounted are a run of the keys, in order.
		const keys = boxes.map((b) => b.getAttribute(ITEM_KEY_ATTR));
		const at = ["a", "b", "c"].indexOf(keys[0] ?? "");
		expect(keys).toEqual(["a", "b", "c"].slice(at, at + keys.length));
	});

	it("spaces by the item's place in the List, not in what is mounted", () => {
		draw(["a", "b"], settings({ virtualize: true }));
		const byKey = new Map(
			[...host.querySelectorAll<HTMLElement>("[data-slot=windowed-item]")].map((b) => [
				b.getAttribute(ITEM_KEY_ATTR),
				b.querySelector<HTMLElement>("[data-list-item]")?.className ?? "",
			]),
		);
		if (byKey.has("a")) expect(byKey.get("a")).not.toContain("pt-doc-cell-gap");
		if (byKey.has("b")) expect(byKey.get("b")).toContain("pt-doc-cell-gap");
	});

	it("fills the handle", () => {
		draw(["a"], settings({ virtualize: true }));
		expect(typeof handle.current?.scrollToKey).toBe("function");
	});

	it("hands the anchor's correct to the list as its layout pass", () => {
		draw(["a"], settings({ virtualize: true }));
		expect(kit.list?.onLayout).toBe(kit.correct);
	});

	it("keeps the row of every cell it holds, and lets go as they leave", () => {
		draw(["a", "b", "c"], settings({ virtualize: true }));
		expect(kept.ids.sort()).toEqual(["a", "b", "c"]);
		draw(["b", "c", "d"], settings({ virtualize: true }));
		expect(kept.ids.sort()).toEqual(["b", "c", "d"]);
		draw(["b", "c", "d"], settings({ virtualize: false }));
		expect(kept.ids).toEqual([]);
	});

	it("scrolls with the page outside a slot", () => {
		draw(["a"], settings({ virtualize: true }), false);
		expect(kit.list?.scroller).toBeNull();
	});
});

describe("the scroll anchor", () => {
	it("holds the slot's scroller over the plane's content", () => {
		draw(["a"], settings());
		const [on, options] = lastAnchor();
		expect(on).toBe(scroller);
		expect(options?.content).toBe(content());
		expect(options?.bottom).toBe(false);
	});

	it("is on whether drawn plainly or windowed", () => {
		draw(["a"], settings({ virtualize: true }));
		expect(lastAnchor()[0]).toBe(scroller);
	});

	it("is inert outside a slot", () => {
		draw(["a"], settings(), false);
		expect(lastAnchor()[0]).toBeNull();
		expect(kit.pins).toBe(0);
	});

	it("follows in bottom mode, pinned as following starts and not again while it lasts", () => {
		draw(["a"], settings());
		expect(kit.pins).toBe(0);
		const bottom: Follow = "bottom";
		draw(["a"], settings({ follow: bottom }));
		expect(lastAnchor()[1]?.bottom).toBe(true);
		expect(kit.pins).toBe(1);
		draw(["a", "b"], settings({ follow: bottom }));
		expect(kit.pins).toBe(1);
		draw(["a", "b"], settings());
		expect(lastAnchor()[1]?.bottom).toBe(false);
		draw(["a", "b"], settings({ follow: bottom }));
		expect(kit.pins).toBe(2);
	});
});

describe("the edge loader", () => {
	it("is on only while lazy", () => {
		draw(["a", "b"], settings());
		expect(lastEdge()?.enabled).toBe(false);
		draw(["a", "b"], settings({ lazy: true }));
		expect(lastEdge()?.enabled).toBe(true);
	});

	it("is keyed by the first and last cell held, null while empty", () => {
		draw(["a", "b", "c"], settings({ lazy: true }));
		expect(lastEdge()).toMatchObject({ startKey: "a", endKey: "c" });
		draw(["z", "a", "b", "c"], settings({ lazy: true }));
		expect(lastEdge()).toMatchObject({ startKey: "z", endKey: "c" });
		draw([], settings({ lazy: true }));
		expect(lastEdge()).toMatchObject({ startKey: null, endKey: null });
	});

	it("asks through the List's onNearEdge", () => {
		draw(["a"], settings({ lazy: true }));
		lastEdge()?.onNearEdge("start");
		expect(onNearEdge).toHaveBeenCalledWith("start");
	});

	it("watches the slot's scroller, windowed or not", () => {
		draw(["a"], settings({ lazy: true, virtualize: true }));
		expect(kit.edge.at(-1)?.[0]).toBe(scroller);
	});
});
