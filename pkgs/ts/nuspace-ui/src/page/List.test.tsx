// The List over the real kit: WindowedList and useScrollAnchor as they ship,
// nothing mocked but jsdom's missing layout. The Viewer's scroller is VIEWPORT
// tall and scrolled where a test puts it; a mounted item box is ITEM tall (the
// Block estimate); the content under the scroller is `height` tall. What is
// checked is the composition: what mounts plainly and windowed, which element
// carries each key, and the handle reaching a Block not mounted.

import { ITEM_KEY_ATTR, type WindowedListHandle } from "@nustackdev/ui-kit";
import { act, createRef, type RefObject, useRef } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { List } from "./List";
import { drawnRows } from "./layout/model";
import { BLOCK_ESTIMATE } from "./viewport/virtualize";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const VIEWPORT = 300;
/** A mounted item is as tall as one never mounted stands in, so the sums are true. */
const ITEM = BLOCK_ESTIMATE;

let host: HTMLDivElement;
let root: Root;
let scroller: HTMLDivElement;
/** The scroller's scroll state, as a browser would keep it. */
const box = { top: 0, height: 0 };
const handle = createRef<WindowedListHandle | null>() as RefObject<WindowedListHandle | null>;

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
});

afterEach(async () => {
	await act(async () => root.unmount());
	scroller.remove();
	vi.restoreAllMocks();
});

const ks = (n: number) => Array.from({ length: n }, (_, i) => `c${i}`);

const viewport = {
	get current() {
		return scroller;
	},
};

function Page({ ids, virtualize }: { ids: readonly string[]; virtualize: boolean }) {
	const content = useRef<HTMLDivElement | null>(null);
	const rows = drawnRows(
		ids.map((block) => ({ kind: "block", block })),
		[],
	);
	return (
		<List rows={rows} viewport={viewport} content={content} virtualize={virtualize} handle={handle}>
			{({ key }) => <span data-block={key}>{key}</span>}
		</List>
	);
}

/** Draw `ids` on the scroller, ITEM tall each. */
async function draw(ids: readonly string[], virtualize: boolean) {
	box.height = ids.length * ITEM;
	await act(async () => root.render(<Page ids={ids} virtualize={virtualize} />));
	await frame();
}

const frame = () =>
	act(async () => {
		await new Promise<void>((r) => requestAnimationFrame(() => r()));
	});

const blocks = () =>
	[...host.querySelectorAll<HTMLElement>("[data-block]")].map((el) => el.dataset.block);
const keyed = () =>
	[...host.querySelectorAll<HTMLElement>(`[${ITEM_KEY_ATTR}]`)].map((el) => ({
		key: el.getAttribute(ITEM_KEY_ATTR),
		holds: el.querySelector("[data-block]")?.getAttribute("data-block"),
		slot: el.dataset.slot ?? "item",
	}));

describe("drawn plainly over the real kit", () => {
	it("mounts every Block, each item carrying its own key", async () => {
		await draw(ks(40), false);
		expect(blocks()).toEqual(ks(40));
		expect(keyed().every((k) => k.key === k.holds && k.slot === "item")).toBe(true);
		expect(keyed()).toHaveLength(40);
		expect(host.querySelector("[data-slot=windowed-list]")).toBeNull();
		expect(handle.current).toBeNull();
	});
});

describe("windowed over the real kit", () => {
	it("mounts a run from the top, the kit's item boxes carrying the keys", async () => {
		await draw(ks(200), true);
		const shown = blocks();
		expect(shown[0]).toBe("c0");
		expect(shown.length).toBeGreaterThan(VIEWPORT / ITEM);
		expect(shown.length).toBeLessThan(40);
		expect(shown).toEqual(ks(shown.length));
		expect(keyed().every((k) => k.key === k.holds && k.slot === "windowed-item")).toBe(true);
	});

	it("reaches a Block never mounted through the handle", async () => {
		await draw(ks(200), true);
		expect(blocks()).not.toContain("c150");
		await act(async () => {
			expect(handle.current?.scrollToKey("c150", { align: "start" })).toBe(true);
		});
		await frame();
		expect(blocks()).toContain("c150");
		expect(blocks()).not.toContain("c0");
		expect(handle.current?.scrollToKey("gone")).toBe(false);
	});

	it("turns plain and back with the same Blocks held", async () => {
		await draw(ks(20), true);
		await draw(ks(20), false);
		expect(blocks()).toEqual(ks(20));
		await draw(ks(20), true);
		expect(blocks()[0]).toBe("c0");
		expect(typeof handle.current?.scrollToKey).toBe("function");
	});

	it("takes no room while it holds none", async () => {
		await draw([], true);
		expect(host.querySelector("[data-slot=windowed-list]")).toBeNull();
	});
});
