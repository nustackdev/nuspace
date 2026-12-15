// A List over the real kit: WindowedList, useScrollAnchor and useEdgeLoader
// as they ship, nothing mocked but jsdom's missing layout. The slot's
// scroller is VIEWPORT tall and scrolled where a test puts it; a mounted
// item box is ITEM tall (the cell estimate); the content under the scroller is `height` tall.
// What is checked is the composition: what mounts plainly and windowed and
// which element carries each key, the handle reaching a cell not mounted,
// and `onNearEdge` asked once per batch at the edge the view is near.

import { ITEM_KEY_ATTR, type WindowedListHandle } from "@nustackdev/ui-kit";
import { act, createRef, type RefObject, useRef } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { type SlotHost, SlotHostContext } from "../../../slot/host";
import { CELL_ESTIMATE } from "../../viewport/virtualize";
import { List, type ListSettings } from "./List";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const VIEWPORT = 300;
/** A mounted item is as tall as one never mounted stands in, so the sums are true. */
const ITEM = CELL_ESTIMATE;

let host: HTMLDivElement;
let root: Root;
let scroller: HTMLDivElement;
/** The scroller's scroll state, as a browser would keep it. */
const box = { top: 0, height: 0 };
const handle = createRef<WindowedListHandle | null>() as RefObject<WindowedListHandle | null>;
const onNearEdge = vi.fn();

const isItem = (el: Element) => el.getAttribute("data-slot") === "windowed-item";

beforeEach(() => {
	globalThis.ResizeObserver ??= class {
		observe() {}
		unobserve() {}
		disconnect() {}
	} as unknown as typeof ResizeObserver;
	vi.spyOn(Element.prototype, "getClientRects").mockImplementation(function (this: Element) {
		return (isItem(this) ? [this.getBoundingClientRect()] : []) as unknown as DOMRectList;
	});
	vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(function (this: Element) {
		return new DOMRect(0, 0, 100, isItem(this) ? ITEM : 0);
	});
	box.top = 0;
	box.height = 0;
	scroller = document.createElement("div");
	Object.defineProperty(scroller, "clientHeight", { get: () => VIEWPORT });
	Object.defineProperty(scroller, "scrollHeight", { get: () => box.height });
	Object.defineProperty(scroller, "scrollTop", {
		get: () => box.top,
		set: (v: number) => {
			box.top = Math.max(0, Math.min(v, Math.max(0, box.height - VIEWPORT)));
		},
	});
	host = document.createElement("div");
	scroller.append(host);
	document.body.append(scroller);
	root = createRoot(host);
	onNearEdge.mockReset();
});

afterEach(async () => {
	await act(async () => root.unmount());
	scroller.remove();
	vi.restoreAllMocks();
});

const ks = (n: number) => Array.from({ length: n }, (_, i) => `c${i}`);

function settings(more: Partial<ListSettings> = {}): ListSettings {
	return { virtualize: false, lazy: false, follow: "none", onNearEdge, handle, ...more };
}

function Plane({ ids, list }: { ids: readonly string[]; list: ListSettings }) {
	const content = useRef<HTMLDivElement | null>(null);
	return (
		<div ref={content}>
			<List {...list} ids={ids} content={content}>
				{(id) => <span data-cell={id}>{id}</span>}
			</List>
		</div>
	);
}

const slot: SlotHost = {
	focused: false,
	active: true,
	viewport: {
		get current() {
			return scroller;
		},
	},
	handle: { current: null },
};

/** Draw `ids` with `list` in the slot; `height` the content's, default ITEM per id. */
async function draw(ids: readonly string[], list: ListSettings, height = ids.length * ITEM) {
	box.height = height;
	await act(async () =>
		root.render(
			<SlotHostContext.Provider value={slot}>
				<Plane ids={ids} list={list} />
			</SlotHostContext.Provider>,
		),
	);
	await frame();
}

const frame = () =>
	act(async () => {
		await new Promise<void>((r) => requestAnimationFrame(() => r()));
	});

/** The person scrolls the slot to `top`. */
async function scroll(top: number) {
	await act(async () => {
		scroller.dispatchEvent(new Event("wheel"));
		scroller.scrollTop = top;
		scroller.dispatchEvent(new Event("scroll"));
	});
	await frame();
}

const cells = () =>
	[...host.querySelectorAll<HTMLElement>("[data-cell]")].map((el) => el.dataset.cell);
const keyed = () =>
	[...host.querySelectorAll<HTMLElement>(`[${ITEM_KEY_ATTR}]`)].map((el) => ({
		key: el.getAttribute(ITEM_KEY_ATTR),
		holds: el.querySelector("[data-cell]")?.getAttribute("data-cell"),
		slot: el.dataset.slot ?? "item",
	}));

describe("drawn plainly over the real kit", () => {
	it("mounts every cell, each List item carrying its own key", async () => {
		await draw(ks(40), settings());
		expect(cells()).toEqual(ks(40));
		expect(keyed().every((k) => k.key === k.holds && k.slot === "item")).toBe(true);
		expect(keyed()).toHaveLength(40);
		expect(host.querySelector("[data-slot=windowed-list]")).toBeNull();
		expect(handle.current).toBeNull();
	});
});

describe("windowed over the real kit", () => {
	it("mounts a run from the top, the kit's item boxes carrying the keys", async () => {
		await draw(ks(200), settings({ virtualize: true }));
		const shown = cells();
		expect(shown[0]).toBe("c0");
		expect(shown.length).toBeGreaterThan(VIEWPORT / ITEM);
		expect(shown.length).toBeLessThan(40);
		expect(shown).toEqual(ks(shown.length));
		expect(keyed().every((k) => k.key === k.holds && k.slot === "windowed-item")).toBe(true);
		expect(host.querySelectorAll("[data-list-item][data-key]")).toHaveLength(0);
	});

	it("reaches a cell never mounted through the handle", async () => {
		await draw(ks(200), settings({ virtualize: true }));
		expect(cells()).not.toContain("c150");
		await act(async () => {
			expect(handle.current?.scrollToKey("c150", { align: "start" })).toBe(true);
		});
		await frame();
		expect(cells()).toContain("c150");
		expect(cells()).not.toContain("c0");
		expect(handle.current?.scrollToKey("gone")).toBe(false);
	});

	it("turns plain and back with the same cells held", async () => {
		await draw(ks(20), settings({ virtualize: true }));
		await draw(ks(20), settings());
		expect(cells()).toEqual(ks(20));
		await draw(ks(20), settings({ virtualize: true }));
		expect(cells()[0]).toBe("c0");
		expect(typeof handle.current?.scrollToKey).toBe("function");
	});
});

describe("near_edge over the real kit", () => {
	it("asks nothing while not lazy", async () => {
		await draw(ks(10), settings());
		await scroll(10 * ITEM);
		expect(onNearEdge).not.toHaveBeenCalled();
	});

	it("asks for the start once at the top, again only after a batch lands there", async () => {
		await draw(ks(100), settings({ lazy: true }));
		expect(onNearEdge.mock.calls).toEqual([["start"]]);
		await scroll(0);
		expect(onNearEdge.mock.calls).toEqual([["start"]]);
		await draw(
			[...ks(100).map((id) => `n${id}`), ...ks(100)],
			settings({ lazy: true }),
			200 * ITEM,
		);
		await scroll(0);
		expect(onNearEdge.mock.calls).toEqual([["start"], ["start"]]);
	});

	it("asks for the end as the view nears it, windowed too", async () => {
		await draw(ks(100), settings({ lazy: true, virtualize: true }));
		onNearEdge.mockReset();
		await scroll(40 * ITEM);
		expect(onNearEdge).not.toHaveBeenCalled();
		await scroll(100 * ITEM - VIEWPORT);
		expect(onNearEdge.mock.calls).toEqual([["end"]]);
		await scroll(100 * ITEM - VIEWPORT - 10);
		expect(onNearEdge.mock.calls).toEqual([["end"]]);
	});

	it("asks for both edges of an empty List", async () => {
		await draw([], settings({ lazy: true }));
		expect(onNearEdge.mock.calls.map(([e]) => e).sort()).toEqual(["end", "start"]);
	});
});
